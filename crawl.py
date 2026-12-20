"""Crawl tin tuyển dụng.

    python crawl.py                      # tất cả nguồn
    python crawl.py arbeitnow remotive   # chỉ vài nguồn
    python crawl.py topcv --max-pages 1  # thử nhanh

Chạy mỗi ngày một lần (run_daily.bat), rồi chạy build_db.py để cập nhật database.
"""
import argparse
import sys

from jobpulse.crawlers import CRAWLERS


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Crawl tin tuyển dụng")
    parser.add_argument("sources", nargs="*", default=list(CRAWLERS), choices=list(CRAWLERS))
    parser.add_argument("--max-pages", type=int, default=10)
    args = parser.parse_args()

    failed = False
    for name in args.sources:
        try:
            count = CRAWLERS[name](max_pages=args.max_pages).run()
            print(f"{name}: {count} tin")
        except NotImplementedError as exc:
            print(f"{name}: bỏ qua, {exc}")
        except Exception as exc:
            print(f"{name}: LỖI {exc}")
            failed = True
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
