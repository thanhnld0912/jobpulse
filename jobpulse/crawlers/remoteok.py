"""Remote OK: API công khai, việc làm remote trên toàn thế giới (nhiều tin ở Mỹ), có lương ở một phần tin.

Tài liệu và điều khoản nằm ngay trong phần tử đầu của API: phải dẫn link về tin trên Remote OK
(link thường, không nofollow) và ghi tên Remote OK là nguồn. Không dùng logo Remote OK.
API trả về khoảng 100 tin mới nhất, không phân trang.
"""
from datetime import datetime, timezone

from jobpulse.crawlers.base import BaseCrawler, html_to_text


class RemoteOKCrawler(BaseCrawler):
    name = "remoteok"
    api = "https://remoteok.com/api"

    def crawl(self):
        data = self.get(self.api).json()
        for job in data[1:]:          # phần tử 0 là điều khoản sử dụng
            low, high = job.get("salary_min") or 0, job.get("salary_max") or 0
            salary = f"{low} - {high} USD/năm" if high else None
            yield self.record(
                external_id=job["id"],
                url=job["url"],
                title=job["position"],
                company=job.get("company"),
                location_raw="Remote - " + (job.get("location") or "Worldwide"),
                work_type="remote",
                salary_raw=salary,
                description=html_to_text((job.get("description") or "").replace("Â\xa0", " ").replace("Â", "")),
                posted_date=datetime.fromtimestamp(int(job["epoch"]), timezone.utc).date().isoformat(),
            )
