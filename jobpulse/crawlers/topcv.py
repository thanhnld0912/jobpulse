"""TopCV: KHÔNG LÀM. Ngày 20/12/2026 mọi trang tìm việc của TopCV trả 403 kèm trang kiểm tra Cloudflare
("Just a moment..."). Theo quy tắc của nhóm thì dừng, không vượt qua. Nguồn Việt Nam thay thế: vietnamworks.py
(đã chạy được), ITviec và Saramin (robots.txt cho phép, trang trả 200).

Hướng dẫn cũ, giữ lại để tham khảo khi viết crawler đọc HTML (ITviec, Saramin):

robots.txt của TopCV (kiểm tra ngày 20/12/2026) không cấm các trang tìm việc. CareerViet cấm /vi/jobs/*
nên nhóm không crawl CareerViet.

Các bước:
1. Mở trang danh sách việc IT trên trình duyệt, ví dụ https://www.topcv.vn/tim-viec-lam-it-phan-mem-c10026
   (kiểm tra lại link), bấm F12 để tìm thẻ HTML chứa mỗi tin và link sang trang sau.
2. Với mỗi tin, lấy: mã tin (thường nằm trong link), tiêu đề, công ty, địa điểm, lương, ngày đăng.
   Ngày đăng là bắt buộc: "Đăng 3 ngày trước" phải đổi thành ngày cụ thể (dùng regex và timedelta).
3. Mô tả chỉ có ở trang chi tiết: lấy cho ít tin thôi (mỗi request nghỉ 3 giây) hoặc để None.
4. Nếu trang trả về 403 hoặc trang kiểm tra Cloudflare thì DỪNG, không tìm cách vượt qua; chuyển sang nguồn khác.
5. Chạy thử: python crawl.py topcv --max-pages 1
"""
from jobpulse.crawlers.base import BaseCrawler


class TopCVCrawler(BaseCrawler):
    name = "topcv"
    start_url = "https://www.topcv.vn/tim-viec-lam-it-phan-mem-c10026"

    def crawl(self):
        # Gợi ý cấu trúc:
        # for page in range(1, self.max_pages + 1):
        #     soup = BeautifulSoup(self.get(self.start_url, params={"page": page}).text, "html.parser")
        #     for item in soup.select("..."):
        #         yield self.record(external_id=..., url=..., title=..., company=..., location_raw=...,
        #                           salary_raw=..., posted_date=...)
        raise NotImplementedError("TopCV chưa làm, xem hướng dẫn đầu file topcv.py")
