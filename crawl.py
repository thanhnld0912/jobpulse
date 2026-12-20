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
    # Không dùng choices=: argparse kiểm tra cả danh sách mặc định như một giá trị và báo
    # "invalid choice" khi chạy không kèm tên nguồn. Tự kiểm tra tên ở dưới.
    parser.add_argument("sources", nargs="*", metavar="nguồn",
                        help=f"bỏ trống = tất cả; chọn trong: {', '.join(CRAWLERS)}")
    parser.add_argument("--max-pages", type=int, default=10)
    args = parser.parse_args()

    sources = args.sources or list(CRAWLERS)
    unknown = [name for name in sources if name not in CRAWLERS]
    if unknown:
        parser.error(f"không có nguồn {', '.join(unknown)}. Chỉ dùng: {', '.join(CRAWLERS)} "
                     "(viết thường, không có .com)")

    failed = False
    for name in sources:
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
