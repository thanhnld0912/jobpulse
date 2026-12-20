"""Remotive: API công khai cho việc làm remote, có lương ở một phần tin.

Tài liệu: https://remotive.com/api-documentation
Điều khoản: ghi nguồn Remotive và dẫn link về tin gốc, không đăng lại tin lên trang tuyển dụng khác,
chỉ gọi vài lần mỗi ngày. Tin trên API chậm 24 giờ.
"""
from jobpulse.crawlers.base import BaseCrawler, html_to_text


class RemotiveCrawler(BaseCrawler):
    name = "remotive"
    api = "https://remotive.com/api/remote-jobs"

    def crawl(self):
        data = self.get(self.api).json()   # một lần gọi trả về toàn bộ tin
        for job in data["jobs"]:
            yield self.record(
                external_id=job["id"],
                url=job["url"],
                title=job["title"],
                company=job.get("company_name"),
                location_raw="Remote - " + (job.get("candidate_required_location") or ""),
                work_type="remote",
                salary_raw=job.get("salary") or None,
                description=html_to_text(job.get("description")),
                posted_date=(job.get("publication_date") or "")[:10] or None,
            )
