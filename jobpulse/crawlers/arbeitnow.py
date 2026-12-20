"""Arbeitnow: API việc làm công khai, miễn phí, chủ yếu ở châu Âu.

Tài liệu: https://www.arbeitnow.com/blog/job-board-api
Điều khoản: không gọi dồn dập, ghi nguồn và dẫn link về Arbeitnow. Không có lương.
"""
from datetime import datetime, timezone

from jobpulse.crawlers.base import BaseCrawler, html_to_text


class ArbeitnowCrawler(BaseCrawler):
    name = "arbeitnow"
    api = "https://www.arbeitnow.com/api/job-board-api"

    def crawl(self):
        url, pages = self.api, 0
        while url and pages < self.max_pages:   # 300 tin/trang, mới nhất trước
            data = self.get(url).json()
            pages += 1
            for job in data["data"]:
                yield self.record(
                    external_id=job["slug"],
                    url=job["url"],
                    title=job["title"],
                    company=job["company_name"],
                    location_raw=job.get("location") or "",
                    work_type="remote" if job.get("remote") else None,
                    description=html_to_text(job.get("description")),
                    posted_date=datetime.fromtimestamp(job["created_at"], timezone.utc).date().isoformat(),
                )
            url = data["links"].get("next")
