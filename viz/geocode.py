"""Đổi tên địa điểm của tin tuyển dụng thành toạ độ để vẽ bản đồ.

Giống bài "Building a map from geocoded data": gọi dịch vụ geocode (ở đây là Nominatim của
OpenStreetMap, miễn phí, không cần key), lưu kết quả vào viz/geocache.json để
không gọi lại, tránh bị giới hạn và chạy dở thì chạy tiếp được.

    python viz/geocode.py                # mặc định chỉ các địa điểm có từ 2 tin trở lên
    python viz/geocode.py --min-jobs 1   # tất cả

Quy định của Nominatim: tối đa 1 request mỗi giây, ghi rõ tên ứng dụng, lưu cache.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from jobpulse.source_stats import connect, places  # noqa: E402

CACHE = Path(__file__).with_name("geocache.json")
URL = "https://nominatim.openstreetmap.org/search"
HEADERS = {"User-Agent": "JobPulse student project (job market dashboard)"}


def load_cache():
    return json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}


def save_cache(cache):
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Geocode địa điểm của tin tuyển dụng")
    parser.add_argument("--min-jobs", type=int, default=2)
    args = parser.parse_args()

    totals = {}
    for (query, _source), n in places(connect()).items():
        totals[query] = totals.get(query, 0) + n
    cache = load_cache()
    todo = [q for q, n in sorted(totals.items(), key=lambda x: -x[1]) if n >= args.min_jobs and q not in cache]
    print(f"{len(totals)} địa điểm, đã có {len(cache)} trong cache, cần tìm {len(todo)} (khoảng {len(todo)} giây)")

    for i, query in enumerate(todo, 1):
        try:
            resp = requests.get(URL, params={"q": query, "format": "json", "limit": 1}, headers=HEADERS, timeout=30)
            if resp.status_code in (403, 429):
                print(f"Nominatim trả {resp.status_code}, dừng. Chạy lại sau.")
                break
            resp.raise_for_status()
            hits = resp.json()
        except requests.RequestException as exc:
            print(f"lỗi với {query!r}: {exc}")
            time.sleep(5)
            continue
        cache[query] = [float(hits[0]["lat"]), float(hits[0]["lon"])] if hits else None   # None: không tìm thấy
        if i % 20 == 0 or i == len(todo):
            save_cache(cache)
            print(f"  {i}/{len(todo)}")
        time.sleep(1.1)
    save_cache(cache)
    found = sum(v is not None for v in cache.values())
    print(f"Xong: {found}/{len(cache)} địa điểm có toạ độ. Tiếp theo: python viz/build_data.py")


if __name__ == "__main__":
    main()
