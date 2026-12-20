"""Jobicy: API công khai, việc làm remote, có ghi quốc gia ứng viên cần ở (jobGeo).

Tài liệu: https://jobi.cy/apidocs
Điều khoản: ghi rõ nguồn Jobicy kèm link, nút ứng tuyển phải dẫn về link tin gốc trong API.
Chỉ lấy nhóm ngành kỹ thuật (industry=engineering).
"""
from jobpulse.crawlers.base import BaseCrawler, html_to_text


class JobicyCrawler(BaseCrawler):
    name = "jobicy"
    api = "https://jobicy.com/api/jobs"

    def crawl(self):
        params, pages = {"count": 50, "industry": "engineering"}, 0
        while pages < self.max_pages:
            data = self.get(self.api, params=params).json()
            pages += 1
            for job in data.get("jobs", []):
                low, high = job.get("salaryMin"), job.get("salaryMax")
                salary = None
                if high:
                    salary = f"{low or high} - {high} {job.get('salaryCurrency') or ''}/{job.get('salaryPeriod') or ''}"
                yield self.record(
                    external_id=job["id"],
                    url=job["url"],
                    title=job["jobTitle"],
                    company=job.get("companyName"),
                    location_raw="Remote - " + (job.get("jobGeo") or "Anywhere"),
                    work_type="remote",
                    salary_raw=salary,
                    description=html_to_text(job.get("jobDescription")),
                    posted_date=(job.get("pubDate") or "")[:10] or None,
                )
            if not data.get("hasMore") or not data.get("nextCursor"):
                break
            params["cursor"] = data["nextCursor"]
