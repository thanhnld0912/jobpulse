"""Tính nghề nào đang lên (người C phát triển tiếp).

So sánh 2 giai đoạn liền nhau, mỗi giai đoạn `days` ngày, theo ngày đăng tin:
- tăng tỉ trọng: % tin của nghề trong giai đoạn gần so với giai đoạn trước.
  Dùng tỉ trọng thay vì số tin tuyệt đối vì tin cũ đã đóng sẽ không còn thấy khi crawl.
- tăng lương: thay đổi của lương trung vị (chỉ các tin có ghi lương).
- điểm = 0.6 x tăng tỉ trọng + 0.4 x tăng lương. Nhóm có ít hơn `min_jobs` tin ở một giai đoạn bị bỏ qua.

    python -m jobpulse.trends
"""
import sqlite3
import sys
from datetime import date, timedelta
from statistics import median

from jobpulse.contract import DB_PATH

TABLES = {
    # bảng: (cột lương thấp, cột lương cao, đơn vị)
    "jobs": ("salary_min_vnd", "salary_max_vnd", "VND/tháng"),
    "history_jobs": ("salary_min_usd_year", "salary_max_usd_year", "USD/năm"),
}


def _growth(new, old):
    return (new - old) / old if old else None


def rising_roles(con, table="jobs", days=7, end=None, region=None, min_jobs=20):
    low_col, high_col, _ = TABLES[table]
    if end is None:   # mặc định: hết ngày đăng mới nhất trong dữ liệu
        end = con.execute(f"SELECT MAX(posted_date) FROM {table}").fetchone()[0]
        if end is None:
            return {"periods": (None, None, None), "results": []}
        end = (date.fromisoformat(end) + timedelta(days=1)).isoformat()
    mid = (date.fromisoformat(end) - timedelta(days=days)).isoformat()
    start = (date.fromisoformat(end) - timedelta(days=2 * days)).isoformat()

    sql = f"""SELECT role, posted_date >= ?, ({low_col} + {high_col}) / 2.0
              FROM {table} WHERE posted_date >= ? AND posted_date < ?"""
    params = [mid, start, end]
    if region:
        sql += " AND region = ?"
        params.append(region)

    stats, totals = {}, [0, 0]   # totals[0] = giai đoạn trước, totals[1] = giai đoạn gần
    for role, recent, salary in con.execute(sql, params):
        totals[recent] += 1
        if role == "Khác":
            continue
        s = stats.setdefault(role, {"n": [0, 0], "salary": [[], []]})
        s["n"][recent] += 1
        if salary is not None:
            s["salary"][recent].append(salary)

    results = []
    for role, s in stats.items():
        (n_old, n_new), (sal_old, sal_new) = s["n"], s["salary"]
        if min(n_old, n_new) < min_jobs or not all(totals):
            continue
        share_old, share_new = n_old / totals[0], n_new / totals[1]
        share_growth = _growth(share_new, share_old)
        salary_old = median(sal_old) if len(sal_old) >= 5 else None
        salary_new = median(sal_new) if len(sal_new) >= 5 else None
        salary_growth = _growth(salary_new, salary_old) if salary_old and salary_new else None
        results.append({
            "role": role, "jobs_before": n_old, "jobs_recent": n_new,
            "share_before": share_old, "share_recent": share_new, "share_growth": share_growth,
            "salary_before": salary_old, "salary_recent": salary_new, "salary_growth": salary_growth,
            "score": 0.6 * share_growth + 0.4 * (salary_growth or 0),
        })
    results.sort(key=lambda r: r["score"], reverse=True)
    return {"periods": (start, mid, end), "results": results}


def print_report(con, table, **kwargs):
    report = rising_roles(con, table, **kwargs)
    start, mid, end = report["periods"]
    print(f"\n{table}: {start} -> {mid} so với {mid} -> {end} ({TABLES[table][2]})")
    print(f"{'Nghề':20}{'Tin trước':>10}{'Tin gần':>9}{'Tỉ trọng':>10}{'Lương':>9}{'Điểm':>8}")
    for r in report["results"]:
        salary = "" if r["salary_growth"] is None else f"{r['salary_growth']:+.1%}"
        print(f"{r['role']:20}{r['jobs_before']:>10,}{r['jobs_recent']:>9,}{r['share_growth']:>+10.1%}"
              f"{salary:>9}{r['score']:>+8.3f}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    connection = sqlite3.connect(DB_PATH)
    print_report(connection, "history_jobs", days=28)
    print_report(connection, "history_jobs", days=28, region="Mỹ")
    print_report(connection, "jobs", days=3, min_jobs=10)
