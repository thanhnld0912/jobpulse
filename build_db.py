"""Tạo lại data/jobpulse.db từ các file đã crawl và dữ liệu lịch sử (người B phụ trách).

    python build_db.py

Database được tạo lại từ đầu mỗi lần chạy, nên KHÔNG đưa jobpulse.db lên GitHub:
mỗi người tự chạy lệnh này sau khi pull. Dữ liệu gốc nằm trong data/crawled và data/history,
cộng thêm data/external nếu có (không có trên GitHub, xem jobpulse/external.py).
"""
import csv
import gzip
import json
import sqlite3
import sys

from jobpulse import crud
from jobpulse.contract import CRAWLED_DIR, DB_PATH, HISTORY_DIR, RUNS_LOG
from jobpulse.external import load_external
from jobpulse.normalize import (
    SKILLS, classify_level, classify_region, classify_role_full, extract_skills, find_duplicates, parse_salary,
)

SCHEMA = """
CREATE TABLE jobs (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL REFERENCES sources(name), external_id TEXT NOT NULL,
    title TEXT NOT NULL, company TEXT, role TEXT NOT NULL,
    role_derived INTEGER NOT NULL DEFAULT 0,                           -- 1: nghề đoán từ mô tả vì tiêu đề không đủ
    level TEXT NOT NULL,
    region TEXT NOT NULL, location_raw TEXT, work_type TEXT,
    salary_raw TEXT, salary_min_vnd INTEGER, salary_max_vnd INTEGER,   -- VND/tháng
    posted_date TEXT,
    first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,                 -- ngày crawl đầu tiên / gần nhất thấy tin
    url TEXT, description TEXT,
    duplicate_of INTEGER REFERENCES jobs(id) ON DELETE SET NULL,     -- tin trùng: id tin gốc; NULL: tin gốc
    UNIQUE (source, external_id)
);
-- Mỗi tin tuyển một lần: bỏ tin đăng lại và tin trùng giữa các nguồn. Dùng view này khi đếm tin hoặc so xu hướng.
CREATE VIEW jobs_unique AS SELECT * FROM jobs WHERE duplicate_of IS NULL;
CREATE TABLE skills (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE job_skills (
    job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    skill_id INTEGER NOT NULL REFERENCES skills(id),
    PRIMARY KEY (job_id, skill_id)
);
CREATE TABLE crawl_runs (
    id INTEGER PRIMARY KEY, source TEXT, started_at TEXT, finished_at TEXT, jobs INTEGER, status TEXT, error TEXT
);
-- Dữ liệu lịch sử của HeadcountLabs (chủ yếu Mỹ), lương USD/năm
CREATE TABLE history_jobs (
    id INTEGER PRIMARY KEY, job_id TEXT, title TEXT, role TEXT, level TEXT, company TEXT, city TEXT,
    country TEXT, region TEXT, work_type TEXT, salary_min_usd_year REAL, salary_max_usd_year REAL, posted_date TEXT
);
CREATE INDEX idx_jobs_role ON jobs(role, posted_date);
CREATE INDEX idx_history_role ON history_jobs(role, posted_date);
"""


def load_crawled():
    """Gộp mọi lần crawl: giữ bản ghi mới nhất của mỗi tin, kèm ngày thấy đầu tiên và gần nhất."""
    latest, seen = {}, {}
    for path in sorted(CRAWLED_DIR.glob("*/*.jsonl.gz")):   # tên file là ngày, nên sắp xếp = theo thời gian
        day = path.name[:10]
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                key = (rec["source"], rec["external_id"])
                latest[key] = rec
                first, _ = seen.get(key, (day, day))
                seen[key] = (first, day)
    return latest, seen


def build():
    DB_PATH.unlink(missing_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")
    latest, seen = load_crawled()
    crud.seed_sources(con, {source for source, _ in latest})   # bảng sources phải có trước jobs (khoá ngoại)
    default_region = crud.default_regions(con)
    con.executescript(SCHEMA)
    skill_ids = {name: i for i, name in enumerate(SKILLS, 1)}
    con.executemany("INSERT INTO skills VALUES (?, ?)", [(i, n) for n, i in skill_ids.items()])

    links, dedup_input = [], []
    for job_id, ((source, external_id), rec) in enumerate(latest.items(), 1):
        low, high = parse_salary(rec["salary_raw"])
        region = classify_region(rec["location_raw"], default_region[source])
        role, role_derived = classify_role_full(rec["title"], rec["description"])
        con.execute("INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, NULL)", (
            job_id, source, external_id, rec["title"], rec["company"], role, int(role_derived),
            classify_level(rec["title"]), region, rec["location_raw"], rec["work_type"], rec["salary_raw"],
            low, high, rec["posted_date"], *seen[(source, external_id)], rec["url"], rec["description"]))
        links += [(job_id, skill_ids[name]) for name in extract_skills(rec["description"])]
        dedup_input.append({"id": job_id, "source": source, **rec})
    con.executemany("INSERT INTO job_skills VALUES (?, ?)", links)
    duplicates = find_duplicates(dedup_input)
    con.executemany("UPDATE jobs SET duplicate_of = ? WHERE id = ?", [(o, d) for d, o in duplicates.items()])

    if RUNS_LOG.exists():
        with open(RUNS_LOG, encoding="utf-8") as f:
            con.executemany(
                "INSERT INTO crawl_runs (source, started_at, finished_at, jobs, status, error) VALUES (?,?,?,?,?,?)",
                [tuple(row.values()) for row in csv.DictReader(f)])

    for path in sorted(HISTORY_DIR.glob("*.csv.gz")):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            rows = [{k: (v or None) for k, v in row.items()} for row in csv.DictReader(f)]
        con.executemany(
            "INSERT INTO history_jobs (job_id, title, role, level, company, city, country, region, work_type,"
            " salary_min_usd_year, salary_max_usd_year, posted_date) VALUES (:job_id, :title, :role, :level,"
            " :company, :city, :country, :region, :work_type, :salary_min_usd_year, :salary_max_usd_year, :posted_date)",
            rows)

    load_external(con)
    con.commit()
    for table in ("sources", "jobs", "jobs_unique", "skills", "job_skills", "crawl_runs", "history_jobs", "vn_baseline_nov",
                  "postings_desc"):
        print(f"  {table}: {con.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]:,} dòng")
    con.close()
    print("Xong:", DB_PATH)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    build()
