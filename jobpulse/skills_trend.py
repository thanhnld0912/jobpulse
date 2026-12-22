"""Kỹ năng nào đang được tuyển nhiều lên (người C phụ trách).

Tỉ trọng của một kỹ năng = số tin nhắc tới kỹ năng đó / số tin IT (bỏ nghề "Khác") có mô tả.
Kỹ năng tách bằng regex trong normalize.SKILLS (bảng job_skills), nên chỉ đếm 53 kỹ năng có trong danh sách.

Đếm trên view `jobs_unique` (đã bỏ tin trùng). Giống trends.py, tin crawl trộn nhiều nguồn mô tả dài ngắn khác nhau (Saramin chỉ có thẻ kỹ năng, Arbeitnow có
mô tả đầy đủ), nên tỉ trọng giai đoạn trước được chuẩn hóa theo cơ cấu nguồn của giai đoạn gần.

Hàm cho web (D gọi rồi vẽ):
    top_skills(con, role=None, region=None, sources=None, limit=20)       kỹ năng được nhắc nhiều nhất
    rising_skills(con, days=7, role=None, region=None, sources=None)     kỹ năng tăng nhanh giữa 2 giai đoạn
    skill_timeseries(con, skills, freq="week", ...)                        tỉ trọng vài kỹ năng theo tuần (vẽ đường)
    skills_nov_vs_dec(con)                                                 kỹ năng Việt Nam, tháng 11 so với tháng 12

    python -m jobpulse.skills_trend
"""
import sqlite3
import sys
from collections import defaultdict
from datetime import date, timedelta

from jobpulse.contract import DB_PATH
from jobpulse.trends import OTHER_ROLE, VN_SOURCES, _growth, default_end
from jobpulse.vn_compare import compare_nov_dec


def _filters(role=None, region=None, sources=None):
    sql, params = " AND j.role != ? AND j.description IS NOT NULL", [OTHER_ROLE]
    if role:
        sql += " AND j.role = ?"
        params.append(role)
    if region:
        sql += " AND j.region = ?"
        params.append(region)
    if sources:
        sql += f" AND j.source IN ({','.join('?' * len(sources))})"
        params += list(sources)
    return sql, params


def top_skills(con, role=None, region=None, sources=None, start=None, end=None, limit=20):
    """Kỹ năng được nhắc nhiều nhất trong tin IT. Trả về {"jobs": tổng số tin, "results": [{skill, jobs, share}]}."""
    extra, params = _filters(role, region, sources)
    if start:
        extra += " AND j.posted_date >= ?"
        params.append(start)
    if end:
        extra += " AND j.posted_date < ?"
        params.append(end)
    total = con.execute(f"SELECT COUNT(*) FROM jobs_unique j WHERE 1=1{extra}", params).fetchone()[0]
    rows = con.execute(f"""
        SELECT s.name, COUNT(*) FROM job_skills js
        JOIN jobs_unique j ON j.id = js.job_id JOIN skills s ON s.id = js.skill_id
        WHERE 1=1{extra} GROUP BY s.name ORDER BY COUNT(*) DESC LIMIT ?""", [*params, limit]).fetchall()
    return {"jobs": total, "results": [{"skill": name, "jobs": n, "share": n / total if total else None}
                                       for name, n in rows]}


def rising_skills(con, days=7, end=None, role=None, region=None, sources=None, min_jobs=10):
    """Kỹ năng tăng tỉ trọng nhanh nhất giữa 2 giai đoạn `days` ngày liền nhau (theo ngày đăng).

    Trả về {"periods": [start, mid, end], "sources", "jobs_before", "jobs_recent", "results": [...]}.
    Mỗi dòng: skill, jobs_before, jobs_recent, share_before, share_recent,
    share_change (chênh lệch tỉ trọng, ví dụ 0.03 = +3 điểm %) và share_growth (tăng tương đối).
    Sắp theo share_change giảm dần: ổn định hơn share_growth khi kỹ năng ít tin.
    Bỏ kỹ năng có ít hơn `min_jobs` tin ở một giai đoạn.
    """
    end = end or default_end(con)
    if end is None:
        return {"periods": [None, None, None], "sources": [], "jobs_before": 0, "jobs_recent": 0, "results": []}
    mid = (date.fromisoformat(end) - timedelta(days=days)).isoformat()
    start = (date.fromisoformat(end) - timedelta(days=2 * days)).isoformat()
    extra, params = _filters(role, region, sources)
    period = "j.posted_date >= ? AND j.posted_date < ?"

    total = defaultdict(lambda: [0, 0])
    for src, recent, n in con.execute(f"""
            SELECT j.source, j.posted_date >= ?, COUNT(*) FROM jobs_unique j
            WHERE {period}{extra} GROUP BY 1, 2""", [mid, start, end, *params]):
        total[src][recent] = n
    counts = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for name, src, recent, n in con.execute(f"""
            SELECT s.name, j.source, j.posted_date >= ?, COUNT(*) FROM job_skills js
            JOIN jobs_unique j ON j.id = js.job_id JOIN skills s ON s.id = js.skill_id
            WHERE {period}{extra} GROUP BY 1, 2, 3""", [mid, start, end, *params]):
        counts[name][src][recent] = n

    used = [s for s, t in total.items() if all(t)]
    recent_total = sum(total[s][1] for s in used)
    report = {"periods": [start, mid, end], "sources": sorted(used),
              "jobs_before": sum(total[s][0] for s in used), "jobs_recent": recent_total, "results": []}
    if not recent_total:
        return report
    weight = {s: total[s][1] / recent_total for s in used}

    for name, by_source in counts.items():
        n_old = sum(by_source[s][0] for s in used)
        n_new = sum(by_source[s][1] for s in used)
        if min(n_old, n_new) < min_jobs:
            continue
        share_old = sum(weight[s] * by_source[s][0] / total[s][0] for s in used)
        share_new = n_new / recent_total
        report["results"].append({
            "skill": name, "jobs_before": n_old, "jobs_recent": n_new,
            "share_before": share_old, "share_recent": share_new,
            "share_change": share_new - share_old, "share_growth": _growth(share_new, share_old),
        })
    report["results"].sort(key=lambda r: r["share_change"], reverse=True)
    return report


def rising_skills_vn(con, days=14, end=None, min_jobs=3):
    """Kỹ năng tăng nhanh trong tin Việt Nam (VietnamWorks)."""
    return rising_skills(con, days=days, end=end, sources=VN_SOURCES, min_jobs=min_jobs)


def skill_timeseries(con, skills, freq="week", role=None, region=None, sources=None, start=None, end=None):
    """Tỉ trọng các kỹ năng `skills` theo tuần (hoặc ngày), để vẽ biểu đồ đường.

    Trả về {"periods": [...], "totals": [...], "skills": {"Python": {"jobs": [...], "share": [...]}, ...}}.
    """
    end = end or default_end(con)
    extra, params = _filters(role, region, sources)
    extra += " AND j.posted_date IS NOT NULL AND j.posted_date < ?"
    params.append(end)
    if start:
        extra += " AND j.posted_date >= ?"
        params.append(start)

    def bucket(posted):
        day = date.fromisoformat(posted)
        return (day - timedelta(days=day.weekday()) if freq == "week" else day).isoformat()

    totals = defaultdict(int)
    for posted, n in con.execute(f"SELECT j.posted_date, COUNT(*) FROM jobs_unique j WHERE 1=1{extra} GROUP BY 1", params):
        totals[bucket(posted)] += n
    counts = defaultdict(lambda: defaultdict(int))
    marks = ",".join("?" * len(skills))
    for name, posted, n in con.execute(f"""
            SELECT s.name, j.posted_date, COUNT(*) FROM job_skills js
            JOIN jobs_unique j ON j.id = js.job_id JOIN skills s ON s.id = js.skill_id
            WHERE s.name IN ({marks}){extra} GROUP BY 1, 2""", [*skills, *params]):
        counts[name][bucket(posted)] += n
    periods = sorted(totals)
    return {"periods": periods, "totals": [totals[p] for p in periods],
            "skills": {s: {"jobs": [counts[s][p] for p in periods],
                           "share": [counts[s][p] / totals[p] for p in periods]} for s in skills}}


def skills_nov_vs_dec(con, **kwargs):
    """Kỹ năng trong tin Việt Nam, tháng 11 so với tháng 12. Xem vn_compare.compare_nov_dec()."""
    report = compare_nov_dec(con, **kwargs)
    return {"method": report["method"], "jobs": [report["nov"]["jobs"], report["dec"]["jobs"]],
            "results": report["skills"], "notes": report["notes"]}


def _print(report, title):
    start, mid, end = report["periods"]
    print(f"\n{title}: {start} -> {mid} ({report['jobs_before']:,} tin) so với {mid} -> {end} "
          f"({report['jobs_recent']:,} tin), nguồn: {', '.join(report['sources'])}")
    print(f"{'Kỹ năng':14}{'Tin trước':>10}{'Tin gần':>9}{'Tỉ trọng trước':>16}{'gần':>8}{'Chênh':>9}")
    for r in report["results"][:8] + [None] + report["results"][-5:]:
        if r is None:
            print("  ...")
            continue
        print(f"{r['skill']:14}{r['jobs_before']:>10,}{r['jobs_recent']:>9,}{r['share_before']:>16.1%}"
              f"{r['share_recent']:>8.1%}{r['share_change'] * 100:>+8.1f}đ")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    connection = sqlite3.connect(DB_PATH)
    print("Top kỹ năng (mọi nguồn):", ", ".join(f"{r['skill']} {r['share']:.0%}"
                                               for r in top_skills(connection, limit=10)["results"]))
    print("Top kỹ năng Việt Nam:", ", ".join(f"{r['skill']} {r['share']:.0%}"
                                           for r in top_skills(connection, sources=VN_SOURCES, limit=10)["results"]))
    _print(rising_skills(connection, days=3), "Kỹ năng tăng nhanh, mọi nguồn")
    _print(rising_skills_vn(connection), "Kỹ năng tăng nhanh, Việt Nam")
