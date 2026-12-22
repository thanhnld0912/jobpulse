"""Định dạng chung của cả nhóm.

Mọi crawler trả về bản ghi có đúng các trường trong RECORD_FIELDS.
Chỉ sửa file này khi cả 4 người đồng ý, vì crawler, chuẩn hóa, phân tích và web đều dựa vào nó.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CRAWLED_DIR = DATA_DIR / "crawled"        # data/crawled/<nguồn>/<ngày>.jsonl.gz, mỗi file là 1 lần crawl
HISTORY_DIR = DATA_DIR / "history"        # dữ liệu lịch sử tải sẵn
RUNS_LOG = CRAWLED_DIR / "runs.csv"       # nhật ký các lần crawl
DB_PATH = DATA_DIR / "jobpulse.db"        # tạo lại bằng: python build_db.py

# Một tin tuyển dụng thô, đúng như crawler đọc được (chưa chuẩn hóa)
RECORD_FIELDS = (
    "source",        # tên nguồn, ví dụ "topcv"
    "external_id",   # mã tin trên trang nguồn, bắt buộc
    "url",           # link tin gốc (bắt buộc giữ để ghi nguồn)
    "title",         # tiêu đề, bắt buộc
    "company",
    "location_raw",  # địa điểm như trang ghi, ví dụ "Quận 1, Hồ Chí Minh"
    "work_type",     # "remote", "hybrid", "onsite" hoặc None
    "salary_raw",    # lương như trang ghi, ví dụ "20 - 30 triệu", None nếu không có
    "description",   # mô tả, dạng chữ thường (đã bỏ thẻ HTML)
    "posted_date",   # ngày đăng YYYY-MM-DD, quan trọng nhất để tính xu hướng
    "crawled_at",    # thời điểm crawl, crawler tự điền
)

WORK_TYPES = ("remote", "hybrid", "onsite")

REGIONS = ("Hà Nội", "TP.HCM", "Đà Nẵng", "Việt Nam khác", "Châu Âu", "Mỹ", "Châu Á", "Remote", "Khác")

# Vùng mặc định khi không đọc được địa điểm
SOURCE_DEFAULT_REGION = {
    "topcv": "Việt Nam khác",
    "vietnamworks": "Việt Nam khác",
    "arbeitnow": "Châu Âu",
    "remotive": "Remote",
    "remoteok": "Remote",
    "jobicy": "Remote",
    "himalayas": "Remote",
    "jobtech": "Châu Âu",          # Thụy Điển
    "mycareersfuture": "Châu Á",   # Singapore
    "hnhiring": "Khác",            # nhiều nước, phần lớn ở Mỹ nhưng tin không ghi thì không đoán
}

# Tỉ giá để quy mọi mức lương về VND/tháng: VND cho 1 đơn vị tiền, chụp một lần cho cả dự án (không đổi theo
# ngày đăng tin, để build_db.py chạy không cần mạng và ra cùng kết quả). Nguồn: Frankfurter (frankfurter.dev,
# tổng hợp tỉ giá ngân hàng trung ương), ngày 22/12/2026. Cập nhật tỉ giá thì đổi cả RATES_DATE.
# Mã nào chưa có ở đây thì normalize.parse_salary bỏ qua lương đó (trả None), không đoán.
RATES_DATE = "2026-12-22"
RATES_TO_VND = {
    "VND": 1, "USD": 26_080, "EUR": 27_920, "GBP": 33_360,
    "SGD": 20_040,   # MyCareersFuture
    "SEK": 2_477,    # JobTech
    "CAD": 18_100, "AUD": 16_880, "CHF": 30_070, "PLN": 6_300, "INR": 283,   # Himalayas, Jobicy, HN
}
