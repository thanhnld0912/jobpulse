"""Tạo data/history/headcount_it_2026.csv.gz từ bộ HeadcountLabs tech-jobs (chụp ngày 19/10/2026).

Đã chạy sẵn, kết quả có trong repo. Chỉ chạy lại khi đổi cách lọc. Cần: pip install pandas pyarrow
    python tools/make_history.py <đường dẫn>/headcount_tech_jobs.parquet

Nguồn: https://huggingface.co/datasets/HeadcountLabs/tech-jobs (ODbL 1.0, phải ghi nguồn Headcount Labs).
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from jobpulse.contract import HISTORY_DIR  # noqa: E402
from jobpulse.normalize import OTHER_ROLE, classify_level, classify_region, classify_role  # noqa: E402

DATE_FROM, DATE_TO = "2026-04-01", "2026-10-19"
PER_YEAR = {"year": 1, "month": 12, "hour": 2080}
EUROPE = set("AT BE BG CH CY CZ DE DK EE ES FI FR GB GR HR HU IE IS IT LT LU LV MT NL NO PL PT RO SE SI SK".split())


def region_of(row):
    if row.location_country == "US":
        return "Mỹ"
    if row.location_country in EUROPE:
        return "Châu Âu"
    if row.location_country == "VN":
        return classify_region(row.location_city, "Việt Nam khác")
    return "Khác"


def main(path):
    df = pd.read_parquet(path)
    df["posted_date"] = df.posted_at.astype(str).str[:10]
    df = df[df.posted_date.between(DATE_FROM, DATE_TO)].copy()
    df["role"] = df.title.map(classify_role)
    df = df[df.role != OTHER_ROLE].copy()
    df["level"] = df.title.map(classify_level)
    df["region"] = df.apply(region_of, axis=1)

    rate = df.pay_interval.map(PER_YEAR).where(df.pay_currency == "USD")
    df["salary_min_usd_year"] = (df.pay_min * rate).round()
    df["salary_max_usd_year"] = (df.pay_max * rate).round()
    bad = ~df.salary_min_usd_year.between(20_000, 600_000) | ~df.salary_max_usd_year.between(20_000, 600_000)
    df.loc[bad, ["salary_min_usd_year", "salary_max_usd_year"]] = None

    out = df.rename(columns={"employer_name": "company", "location_city": "city", "location_country": "country",
                             "work_arrangement": "work_type"})
    out["work_type"] = out.work_type.replace({"in_person": "onsite"})
    out = out[["job_id", "title", "role", "level", "company", "city", "country", "region", "work_type",
               "salary_min_usd_year", "salary_max_usd_year", "posted_date"]].sort_values("posted_date")
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    target = HISTORY_DIR / "headcount_it_2026.csv.gz"
    out.to_csv(target, index=False, encoding="utf-8")
    print(f"{len(out):,} tin, {out.salary_min_usd_year.notna().sum():,} có lương -> {target}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1])
