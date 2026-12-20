"""Số liệu về các nguồn crawl, dùng cho trang trực quan viz/index.html (phần của A).

Mọi hàm nhận một kết nối SQLite tới jobpulse.db và trả về list/dict thuần,
nên web của D cũng gọi lại được mà không cần viết SQL.

    python -m jobpulse.source_stats    # in tóm tắt
"""
import sqlite3
from collections import Counter, defaultdict
import re
from itertools import combinations

from jobpulse.contract import DB_PATH

VN_REGIONS = ("Hà Nội", "TP.HCM", "Đà Nẵng", "Việt Nam khác")
VN_SOURCES = ("vietnamworks", "itviec", "topcv")   # Saramin là trang Hàn Quốc, không thêm ", Việt Nam"
# Địa điểm không đặt lên bản đồ được
NOT_A_PLACE = {"", "remote", "quốc tế", "worldwide", "anywhere", "hybrid", "onsite", "global", "us only"}


def connect(path=DB_PATH):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def _scope_sql(scope):
    """'all': mọi tin; 'vn': chỉ tin ở Việt Nam."""
    if scope == "vn":
        return f"region IN ({','.join('?' * len(VN_REGIONS))})", VN_REGIONS
    return "1", ()


def summary(con):
    """Mỗi nguồn: số tin, tỉ lệ có lương, tỉ lệ có ngày đăng, ngày đăng sớm nhất và muộn nhất."""
    rows = con.execute("""
        SELECT source, COUNT(*), SUM(salary_min_vnd IS NOT NULL OR salary_max_vnd IS NOT NULL),
               SUM(posted_date IS NOT NULL), MIN(posted_date), MAX(posted_date)
        FROM jobs GROUP BY source ORDER BY COUNT(*) DESC""").fetchall()
    return [{"source": s, "jobs": n, "salary_pct": round(100 * sal / n, 1), "date_pct": round(100 * dated / n, 1),
             "first": first, "last": last} for s, n, sal, dated, first, last in rows]


def daily_posted(con):
    """Số tin theo ngày đăng của từng nguồn: {nguồn: [[ngày, số tin], ...]}."""
    out = defaultdict(list)
    for source, day, n in con.execute("""
            SELECT source, posted_date, COUNT(*) FROM jobs WHERE posted_date IS NOT NULL
            GROUP BY source, posted_date ORDER BY source, posted_date"""):
        out[source].append([day, n])
    return dict(out)


def cumulative(daily):
    """Cộng dồn kết quả của daily_posted: {nguồn: [[ngày, tổng đến ngày đó], ...]}."""
    out = {}
    for source, points in daily.items():
        total, acc = 0, []
        for day, n in points:
            total += n
            acc.append([day, total])
        out[source] = acc
    return out


def crawl_runs(con):
    """Mỗi lần crawl: nguồn, thời điểm, số tin, trạng thái."""
    return [{"source": s, "started_at": t, "jobs": n, "status": st}
            for s, t, n, st in con.execute("SELECT source, started_at, jobs, status FROM crawl_runs ORDER BY started_at")]


def places(con):
    """Đếm tin theo địa điểm để geocode: {(chuỗi tìm, nguồn): số tin}.

    Một tin ghi nhiều nơi ("Hà Nội; Hồ Chí Minh") được tính cho từng nơi.
    Tin ở nguồn Việt Nam được thêm ", Việt Nam" để tìm không nhầm sang nước khác.
    Tin remote ("Remote - USA") được đặt ở nước mà công ty tuyển người.
    """
    counts = Counter()
    for source, location, n in con.execute("SELECT source, location_raw, COUNT(*) FROM jobs GROUP BY 1, 2"):
        location = re.sub(r"^remote\s*-\s*", "", location or "", flags=re.I)
        for part in location.split(";"):
            part = re.sub(r"\s*\(.*?\)", "", part).strip()
            if part.lower() in NOT_A_PLACE:
                continue
            query = f"{part}, Việt Nam" if source in VN_SOURCES and "việt nam" not in part.lower() else part
            counts[(query, source)] += n
    return counts


def _job_skills(con, scope):
    where, args = _scope_sql(scope)
    skills = defaultdict(set)
    for job_id, name in con.execute(f"""
            SELECT js.job_id, s.name FROM job_skills js JOIN skills s ON s.id = js.skill_id
            JOIN jobs j ON j.id = js.job_id WHERE {where}""", args):
        skills[job_id].add(name)
    return skills


def skill_counts(con, scope="all"):
    """Số tin nhắc tới mỗi kỹ năng, nhiều nhất trước: [[kỹ năng, số tin], ...]. Dùng cho word cloud."""
    counts = Counter(name for names in _job_skills(con, scope).values() for name in names)
    return [[name, n] for name, n in counts.most_common()]


def pagerank(nodes, edges, damping=0.85, iterations=50):
    """PageRank trên đồ thị vô hướng có trọng số: kỹ năng đi cùng nhiều kỹ năng quan trọng thì điểm cao."""
    neighbours = defaultdict(list)
    for a, b, w in edges:
        neighbours[a].append((b, w))
        neighbours[b].append((a, w))
    strength = {n: sum(w for _, w in neighbours[n]) for n in nodes}
    rank = {n: 1 / len(nodes) for n in nodes}
    for _ in range(iterations):
        rank = {n: (1 - damping) / len(nodes) + damping * sum(rank[m] * w / strength[m] for m, w in neighbours[n])
                for n in nodes}
    return rank


def skill_network(con, scope="all", top=30, max_edges=90):
    """Mạng kỹ năng: hai kỹ năng nối với nhau khi cùng xuất hiện trong một tin.

    Trả về {"nodes": [{"id", "jobs", "rank"}], "links": [{"source", "target", "jobs"}]},
    giữ `top` kỹ năng phổ biến nhất và `max_edges` cặp đi cùng nhau nhiều nhất.
    """
    job_skills = _job_skills(con, scope)
    counts = Counter(name for names in job_skills.values() for name in names)
    keep = {name for name, _ in counts.most_common(top)}
    pairs = Counter()
    for names in job_skills.values():
        pairs.update(combinations(sorted(names & keep), 2))
    edges = [(a, b, n) for (a, b), n in pairs.most_common(max_edges)]
    nodes = sorted({x for a, b, _ in edges for x in (a, b)})
    rank = pagerank(nodes, edges) if nodes else {}
    return {"nodes": [{"id": n, "jobs": counts[n], "rank": round(rank[n], 4)} for n in nodes],
            "links": [{"source": a, "target": b, "jobs": n} for a, b, n in edges]}


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    con = connect()
    for row in summary(con):
        print(f"{row['source']:14} {row['jobs']:6} tin, {row['salary_pct']:5}% có lương, "
              f"ngày đăng {row['first']} → {row['last']}")
    print("Kỹ năng nhiều nhất:", skill_counts(con)[:8])
    net = skill_network(con)
    top = sorted(net["nodes"], key=lambda n: -n["rank"])[:5]
    print("PageRank cao nhất:", [(n["id"], n["rank"]) for n in top])
    print("Số địa điểm cần geocode:", len(places(con)))
