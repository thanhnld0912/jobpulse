"""Himalayas: API công khai, việc làm remote, có lương và quốc gia được tuyển ở nhiều tin.

Tài liệu: https://himalayas.app/api
Điều khoản: ghi nguồn Himalayas và dẫn link về tin gốc. Dùng ô tìm kiếm của API để chỉ lấy tin IT,
20 tin mỗi trang.
"""
from datetime import datetime, timezone

from jobpulse.crawlers.base import BaseCrawler, html_to_text

# Từ khóa tìm kiếm, mỗi từ khóa lấy tối đa max_pages trang. Tin trùng sẽ bị gộp theo external_id.
QUERIES = ("software engineer", "developer", "data", "devops", "machine learning")


class HimalayasCrawler(BaseCrawler):
    name = "himalayas"
    api = "https://himalayas.app/jobs/api/search"

    def crawl(self):
        for query in QUERIES:
            for page in range(1, self.max_pages + 1):
                jobs = self.get(self.api, params={"q": query, "page": page}).json().get("jobs", [])
                for job in jobs:
                    yield self._record(job)
                if len(jobs) < 20:
                    break

    def _record(self, job):
        places = job.get("locationRestrictions") or ["Worldwide"]
        salary = None
        if job.get("maxSalary"):
            salary = (f"{job.get('minSalary') or job['maxSalary']} - {job['maxSalary']} "
                      f"{job.get('currency') or ''}/{job.get('salaryPeriod') or ''}")
        return self.record(
            external_id=job["guid"],
            url=job["applicationLink"],
            title=job["title"],
            company=job.get("companyName"),
            location_raw="Remote - " + "; ".join(places),
            work_type="remote",
            salary_raw=salary,
            description=html_to_text(job.get("description")),
            posted_date=datetime.fromtimestamp(int(job["pubDate"]), timezone.utc).date().isoformat(),
        )
