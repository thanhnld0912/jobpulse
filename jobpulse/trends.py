"""Nghề nào đang lên (người C phụ trách).

So sánh 2 giai đoạn liền nhau, mỗi giai đoạn `days` ngày, theo ngày đăng tin:
- tăng tỉ trọng: % tin của nghề trong giai đoạn gần so với giai đoạn trước.
  Dùng tỉ trọng thay vì số tin tuyệt đối vì tin cũ đã đóng sẽ không còn thấy khi crawl.
- tăng lương: thay đổi của lương trung vị (chỉ các tin có ghi lương).
- điểm = 0.6 x tăng tỉ trọng + 0.4 x tăng lương. Nhóm có ít hơn `min_jobs` tin ở một giai đoạn bị bỏ qua.

Tin crawl đọc từ view `jobs_unique` (bảng `jobs` đã bỏ tin đăng lại và tin trùng giữa các nguồn); muốn đếm cả tin
trùng thì truyền table="jobs". Bảng `jobs` trộn nhiều nguồn giữ tin dài ngắn khác nhau (Arbeitnow ~7 ngày, VietnamWorks ~30 ngày, Himalayas
~2 tháng) và lương khác nước. Nếu cộng gộp thẳng, nghề "tăng" chỉ vì nguồn có nhiều nghề đó chiếm phần lớn hơn
ở giai đoạn gần. Vì vậy với tin crawl:
- tỉ trọng giai đoạn trước được chuẩn hóa theo cơ cấu nguồn của giai đoạn gần (chuẩn hóa trực tiếp);
- tăng lương tính trong từng nguồn rồi lấy trung bình có trọng số, không so lương Mỹ với lương Việt Nam;
- bỏ các ngày từ ngày crawl gần nhất trở đi, vì ngày đó mới crawl được một phần.

Hàm cho web (D gọi rồi vẽ, kết quả là list/dict, đổi sang JSON được):
    rising_roles(con, table="jobs_unique", days=7, region=None, sources=None)   bảng nghề đang lên
    rising_roles_vn(con, days=14)                                         như trên, chỉ tin Việt Nam (VietnamWorks)
    role_timeseries(con, table="jobs_unique", freq="week", ...)                  tỉ trọng mỗi nghề theo tuần/ngày (vẽ đường)

    python -m jobpulse.trends
"""
import sqlite3
import sys
from collections import defaultdict
from datetime import date, timedelta
from statistics import median

from jobpulse.contract import DB_PATH

OTHER_ROLE = "Khác"
VN_SOURCES = ("vietnamworks",)

TABLES = {
    # bảng: (cột lương thấp, cột lương cao, đơn vị)
    "jobs_unique": ("salary_min_vnd", "salary_max_vnd", "VND/tháng"),   # jobs bỏ tin trùng: dùng khi đếm tin
    "jobs": ("salary_min_vnd", "salary_max_vnd", "VND/tháng"),
    "history_jobs": ("salary_min_usd_year", "salary_max_usd_year", "USD/năm"),
}


def _check_table(table):
    """Chỉ nhận tên bảng trong TABLES: tên bảng được ghép vào câu SQL, không để giá trị lạ (từ web) lọt vào."""
    if table not in TABLES:
        raise ValueError(f"table phải là một trong {list(TABLES)}, không phải {table!r}")


def _growth(new, old):
    return (new - old) / old if old else None


def _salary_sql(table):
    """Lương giữa khoảng; tin chỉ ghi một đầu ("Từ 20tr", "Up to $3k") thì lấy đầu đó."""
    low, high, _ = TABLES[table]
    return f"COALESCE(({low} + {high}) / 2.0, {low}, {high})"


CRAWLED_TABLES = ("jobs_unique", "jobs")


def _source_sql(table):
    return "source" if table in CRAWLED_TABLES else "'history'"


def default_end(con, table="jobs_unique"):
    """Ngày kết thúc (không tính) mặc định: sau ngày đăng mới nhất, nhưng không quá ngày crawl gần nhất.

    Ngày crawl gần nhất chỉ có tin đăng trước giờ crawl, nên bị bỏ để giai đoạn gần không bị thiếu tin.
    """
    _check_table(table)
    last_posted = con.execute(f"SELECT MAX(posted_date) FROM {table}").fetchone()[0]
    if last_posted is None:
        return None
    end = date.fromisoformat(last_posted) + timedelta(days=1)
    if table in CRAWLED_TABLES:
        last_crawl = con.execute("SELECT MAX(last_seen) FROM jobs").fetchone()[0]
        if last_crawl:
            end = min(end, date.fromisoformat(last_crawl[:10]))
    return end.isoformat()


def _where(region=None, sources=None, table="jobs_unique"):
    sql, params = "", []
    if region:
        sql += " AND region = ?"
        params.append(region)
    if sources and table in CRAWLED_TABLES:
        sql += f" AND source IN ({','.join('?' * len(sources))})"
        params += list(sources)
    return sql, params


def rising_roles(con, table="jobs_unique", days=7, end=None, region=None, sources=None, min_jobs=20, min_salary=10):
    """Bảng nghề đang lên. Trả về {"periods": [start, mid, end], "unit", "sources", "results": [...]}.

    Mỗi dòng của results: role, jobs_before, jobs_recent, share_before, share_recent, share_growth,
    salary_before, salary_recent, salary_growth, score. Sắp theo score giảm dần.
    `end` là ngày kết thúc, không tính (YYYY-MM-DD); bỏ trống = default_end().
    Tăng lương chỉ tính khi một nguồn có ít nhất `min_salary` tin có lương ở mỗi giai đoạn (ít hơn thì quá nhiễu).
    """
    _check_table(table)
    end = end or default_end(con, table)
    unit = TABLES[table][2]
    if end is None:
        return {"periods": [None, None, None], "unit": unit, "sources": [], "results": []}
    mid = (date.fromisoformat(end) - timedelta(days=days)).isoformat()
    start = (date.fromisoformat(end) - timedelta(days=2 * days)).isoformat()

    extra, params = _where(region, sources, table)
    sql = f"""SELECT {_source_sql(table)}, role, posted_date >= ?, {_salary_sql(table)}
              FROM {table} WHERE posted_date >= ? AND posted_date < ?{extra}"""

    # n[src][role][giai đoạn], total[src][giai đoạn], salary[src][role][giai đoạn]; 0 = trước, 1 = gần
    n = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    total = defaultdict(lambda: [0, 0])
    salary = defaultdict(lambda: defaultdict(lambda: ([], [])))
    for src, role, recent, sal in con.execute(sql, [mid, start, end, *params]):
        total[src][recent] += 1
        n[src][role][recent] += 1
        if sal is not None and role != OTHER_ROLE:
            salary[src][role][recent].append(sal)

    # Chỉ giữ nguồn có tin ở cả 2 giai đoạn; trọng số = cơ cấu nguồn ở giai đoạn gần
    used = [s for s, t in total.items() if all(t)]
    recent_total = sum(total[s][1] for s in used)
    if not recent_total:
        return {"periods": [start, mid, end], "unit": unit, "sources": used, "results": []}
    weight = {s: total[s][1] / recent_total for s in used}

    roles = {r for s in used for r in n[s] if r != OTHER_ROLE}
    results = []
    for role in roles:
        n_old = sum(n[s][role][0] for s in used)
        n_new = sum(n[s][role][1] for s in used)
        if min(n_old, n_new) < min_jobs:
            continue
        share_old = sum(weight[s] * n[s][role][0] / total[s][0] for s in used)   # đã chuẩn hóa theo nguồn
        share_new = sum(n[s][role][1] for s in used) / recent_total
        share_growth = _growth(share_new, share_old)
        if share_growth is None:
            continue

        # Lương: so trong từng nguồn, rồi trung bình có trọng số theo số tin có lương ở giai đoạn gần
        changes, medians = [], ([], [])
        for s in used:
            old, new = salary[s][role]
            if len(old) >= min_salary and len(new) >= min_salary:
                changes.append((len(new), _growth(median(new), median(old))))
            medians[0].extend(old)
            medians[1].extend(new)
        salary_growth = (sum(w * g for w, g in changes) / sum(w for w, _ in changes)) if changes else None
        results.append({
            "role": role, "jobs_before": n_old, "jobs_recent": n_new,
            "share_before": share_old, "share_recent": share_new, "share_growth": share_growth,
            # Lương trung vị gộp chỉ để hiển thị; nhiều nguồn thì có thể lệch vì trộn nước
            "salary_before": median(medians[0]) if len(medians[0]) >= min_salary else None,
            "salary_recent": median(medians[1]) if len(medians[1]) >= min_salary else None,
            "salary_growth": salary_growth,
            "score": 0.6 * share_growth + 0.4 * (salary_growth or 0),
        })
    results.sort(key=lambda r: r["score"], reverse=True)
    return {"periods": [start, mid, end], "unit": unit, "sources": sorted(used), "results": results}


def rising_roles_vn(con, days=14, end=None, min_jobs=5):
    """Nghề đang lên ở Việt Nam (tin VietnamWorks). Ít tin nên mặc định so 2 giai đoạn 14 ngày, tối thiểu 5 tin."""
    return rising_roles(con, "jobs_unique", days=days, end=end, sources=VN_SOURCES, min_jobs=min_jobs)


def role_timeseries(con, table="jobs_unique", freq="week", region=None, sources=None, start=None, end=None):
    """Tỉ trọng tin của mỗi nghề theo từng tuần (hoặc ngày), để vẽ biểu đồ đường.

    Trả về {"periods": ["2026-12-07", ...], "totals": [...], "roles": {"Data": {"jobs": [...], "share": [...]}, ...}}.
    Tuần ghi bằng ngày thứ Hai đầu tuần. Không tính nghề "Khác" vào roles, nhưng có trong totals.
    """
    _check_table(table)
    end = end or default_end(con, table)
    extra, params = _where(region, sources, table)
    sql = f"SELECT posted_date, role FROM {table} WHERE posted_date IS NOT NULL AND posted_date < ?{extra}"
    params = [end, *params]
    if start:
        sql += " AND posted_date >= ?"
        params.append(start)

    counts, totals = defaultdict(lambda: defaultdict(int)), defaultdict(int)
    for posted, role in con.execute(sql, params):
        day = date.fromisoformat(posted)
        key = (day - timedelta(days=day.weekday()) if freq == "week" else day).isoformat()
        totals[key] += 1
        if role != OTHER_ROLE:
            counts[role][key] += 1
    periods = sorted(totals)
    return {
        "periods": periods,
        "totals": [totals[p] for p in periods],
        "roles": {role: {"jobs": [c[p] for p in periods],
                         "share": [c[p] / totals[p] for p in periods]}
                  for role, c in sorted(counts.items())},
    }


def print_report(con, table, **kwargs):
    report = rising_roles(con, table, **kwargs)
    start, mid, end = report["periods"]
    print(f"\n{table}: {start} -> {mid} so với {mid} -> {end} ({report['unit']}), nguồn: {', '.join(report['sources'])}")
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
    print_report(connection, "jobs_unique", days=3, min_jobs=10)
    print_report(connection, "jobs_unique", days=14, sources=VN_SOURCES, min_jobs=5)
