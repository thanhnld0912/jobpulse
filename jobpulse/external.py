"""Nạp dữ liệu ngoài (không do nhóm crawl) vào database.

Các file này KHÔNG có trên GitHub (xem data/external/README.md). Thiếu file nào thì bỏ qua bảng đó.

- vn_baseline_nov: 1.056 tin Việt Nam crawl ngày 19-20/11/2026 bởi repo LinhLaSieuSao/Data_Mining_Engineer.
  Dùng làm mốc tháng 11 để so với dữ liệu nhóm tự crawl. Chỉ tìm 5 nghề dữ liệu/AI, nên chỉ so trong các nghề đó.
- postings_desc: 10.000 tin có lương và mô tả đầy đủ, đăng 09/09-09/10/2026
  (Hugging Face minmaxxxer/job-postings-with-salaries-2026-10, chỉ dùng cho học tập, không đăng lại tin).

Cột *_derived = 1 nghĩa là giá trị do nhóm suy ra, không có sẵn trong tin.
"""
import csv
import re

from jobpulse.contract import DATA_DIR, RATES_TO_VND
from jobpulse.normalize import (
    UNKNOWN_LEVEL, classify_level, classify_region, classify_role_full, extract_skills, level_from_experience,
    normalize_work_type, parse_experience, parse_posted_date, parse_salary, region_from_country,
)

EXTERNAL_DIR = DATA_DIR / "external"
VN_FILE = EXTERNAL_DIR / "vietnam_jobs_2026-11.csv"
POSTINGS_FILE = EXTERNAL_DIR / "postings_with_description_2026-10.parquet"

SCHEMA = """
CREATE TABLE vn_baseline_nov (
    id INTEGER PRIMARY KEY, site TEXT, external_id TEXT, url TEXT, search_keyword TEXT,
    title TEXT, company TEXT, role TEXT, role_derived INTEGER, level TEXT, level_derived INTEGER,
    region TEXT, location_raw TEXT, work_type TEXT, experience_years INTEGER,
    salary_raw TEXT, salary_min_vnd INTEGER, salary_max_vnd INTEGER,            -- VND/tháng
    posted_raw TEXT, posted_date TEXT, posted_date_derived INTEGER, crawled_at TEXT,
    skills TEXT, description TEXT,
    UNIQUE (site, external_id)
);
CREATE TABLE postings_desc (
    id INTEGER PRIMARY KEY, job_id TEXT UNIQUE, title TEXT, company TEXT, role TEXT, role_derived INTEGER,
    level TEXT, level_derived INTEGER,
    region TEXT, city TEXT, country TEXT, work_type TEXT, experience_years INTEGER,
    salary_currency TEXT, salary_period TEXT, salary_min_annual REAL, salary_max_annual REAL,   -- theo đơn vị gốc
    salary_min_vnd INTEGER, salary_max_vnd INTEGER,                                            -- VND/tháng
    posted_date TEXT, url TEXT, skills TEXT, description TEXT
);
"""

_YEARS_RE = re.compile(r"\b(\d{1,2})\s*(?:\+|(?:-|–|to)\s*\d{1,2}\+?)?\s*(?:years?|yrs?)\b[^.\n]{0,40}?experience", re.I)
_SENIORITY = {"entry": "Junior", "junior": "Junior", "mid": "Middle", "senior": "Senior",
              "lead": "Lead/Staff", "staff": "Lead/Staff", "principal": "Lead/Staff",
              "manager": "Manager+", "director": "Manager+", "intern": "Intern"}


def _level(title, years, given=None):
    """Cấp bậc từ tiêu đề, rồi từ trường của nguồn; nếu vẫn không có thì suy từ số năm kinh nghiệm."""
    level = classify_level(title)
    if level == UNKNOWN_LEVEL and given:
        level = _SENIORITY.get(str(given).lower(), UNKNOWN_LEVEL)
    if level == UNKNOWN_LEVEL and (guess := level_from_experience(years)):
        return guess, 1
    return level, 0


def load_vn_baseline(con):
    if not VN_FILE.exists():
        return None
    rows, seen = [], set()
    with open(VN_FILE, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            key = (r["Web"], r["Ma_Tin_Nguon"])
            if key in seen:
                continue
            seen.add(key)
            years = parse_experience(r["Kinh_Nghiem"])
            level, level_derived = _level(r["Tieu_De"], years)
            posted, posted_derived = parse_posted_date(r["Ngay_Dang"], r["Timestamp"])
            low, high = parse_salary(r["Luong"])
            text = "\n".join(filter(None, (r["Mo_Ta_Cong_Viec"], r["Yeu_Cau_Chi_Tiet"])))
            skills = sorted(set(extract_skills(text + "\n" + r["Ky_Nang"])))
            role, role_derived = classify_role_full(r["Tieu_De"], text)   # cùng cách xếp nghề với bảng jobs
            rows.append((r["Web"], r["Ma_Tin_Nguon"], r["URL_Goc"], r["Tu_Khoa_Tim_Kiem"], r["Tieu_De"], r["Ten_Cong_Ty"],
                         role, int(role_derived), level, level_derived,
                         classify_region(r["Dia_Diem"], "Việt Nam khác"), r["Dia_Diem"],
                         normalize_work_type(r["Hinh_Thuc_Lam_Viec"]), years, r["Luong"], low, high,
                         r["Ngay_Dang"], posted, int(posted_derived), r["Timestamp"], ", ".join(skills), text))
    con.executemany(f"INSERT INTO vn_baseline_nov VALUES (NULL{', ?' * 23})", rows)
    return len(rows)


def load_postings_desc(con):
    if not POSTINGS_FILE.exists():
        return None
    import pandas as pd   # chỉ cần khi có file này

    df = pd.read_parquet(POSTINGS_FILE)
    df = df.astype(object).where(df.notna(), None)
    rows = []
    for r in df.itertuples(index=False):
        match = _YEARS_RE.search(r.description or "")
        years = int(match.group(1)) if match and int(match.group(1)) <= 20 else None
        level, level_derived = _level(r.title, years, r.seniority)
        rate = RATES_TO_VND.get(r.salary_currency)
        monthly = [None if (v is None or rate is None) else round(v / 12 * rate)
                   for v in (r.salary_min_annual, r.salary_max_annual)]
        role, role_derived = classify_role_full(r.title, r.description)
        rows.append((r.job_id, r.title, r.company, role, int(role_derived), level, level_derived,
                     region_from_country(r.country_code, r.city), r.city, r.country_code,
                     normalize_work_type(r.workplace_type), years, r.salary_currency, r.salary_period,
                     r.salary_min_annual, r.salary_max_annual, *monthly, str(r.posted_at)[:10], r.url,
                     ", ".join(extract_skills(r.description)), r.description))
    con.executemany(f"INSERT INTO postings_desc VALUES (NULL{', ?' * 22})", rows)
    return len(rows)


def load_external(con):
    con.executescript(SCHEMA)
    for name, loader, path in (("vn_baseline_nov", load_vn_baseline, VN_FILE),
                               ("postings_desc", load_postings_desc, POSTINGS_FILE)):
        count = loader(con)
        if count is None:
            print(f"  {name}: bỏ qua, chưa có file {path.relative_to(DATA_DIR.parent)}")
