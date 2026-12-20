"""Tạo viz/data.js từ data/jobpulse.db cho trang viz/index.html.

Giống các bài trong giáo trình: Python đọc database, ghi số liệu ra file .js,
rồi trang HTML đọc file đó và vẽ. Mở viz/index.html bằng trình duyệt là xem được, không cần server.

    python build_db.py           # nếu vừa git pull dữ liệu mới
    python viz/geocode.py        # nếu có địa điểm mới (có cache, chỉ tìm địa điểm chưa có)
    python viz/build_data.py
"""
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from jobpulse import source_stats as st  # noqa: E402

HERE = Path(__file__).resolve().parent
CACHE = HERE / "geocache.json"
OUT = HERE / "data.js"


def map_points(con):
    """Gộp số tin theo toạ độ: một điểm có thể đến từ nhiều cách viết ("London", "London, UK")."""
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    points, missing = {}, 0
    for (query, source), n in st.places(con).items():
        coords = cache.get(query)
        if not coords:
            missing += n
            continue
        key = (round(coords[0], 1), round(coords[1], 1))   # ~10 km: gộp "Berlin" và "Berlin, Berlin"
        p = points.setdefault(key, {"lat": coords[0], "lon": coords[1], "names": {}, "sources": {}, "jobs": 0})
        p["jobs"] += n
        p["names"][query] = p["names"].get(query, 0) + n
        p["sources"][source] = p["sources"].get(source, 0) + n
    out = []
    for p in points.values():
        name = max(p["names"], key=p["names"].get).removesuffix(", Việt Nam")
        out.append({"lat": p["lat"], "lon": p["lon"], "name": name, "jobs": p["jobs"], "sources": p["sources"]})
    return sorted(out, key=lambda p: -p["jobs"]), missing


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    con = st.connect()
    daily = st.daily_posted(con)
    points, unmapped = map_points(con)
    data = {
        "generated": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "summary": st.summary(con),
        "daily": daily,
        "cumulative": st.cumulative(daily),
        "runs": st.crawl_runs(con),
        "map": points,
        "unmapped": unmapped,
        "words": {scope: st.skill_counts(con, scope) for scope in ("all", "vn")},
        "network": {scope: st.skill_network(con, scope) for scope in ("all", "vn")},
    }
    OUT.write_text("const DATA = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"Đã ghi {OUT.relative_to(HERE.parent)}: {len(points)} điểm trên bản đồ "
          f"({unmapped} lượt tin chưa có toạ độ), {len(data['words']['all'])} kỹ năng. Mở viz/index.html để xem.")


if __name__ == "__main__":
    main()
