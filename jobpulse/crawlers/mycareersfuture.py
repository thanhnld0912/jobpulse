"""MyCareersFuture (Singapore): cổng việc làm của chính phủ Singapore, có lương ở hầu hết các tin.

robots.txt cho phép mọi trang. Dùng API JSON mà chính trang web gọi, chỉ lấy ngành
Information Technology, mới nhất trước, 100 tin mỗi trang. Lương theo SGD/tháng.
"""
from jobpulse.crawlers.base import BaseCrawler, html_to_text

PAGE = 100


class MyCareersFutureCrawler(BaseCrawler):
    name = "mycareersfuture"
    api = "https://api.mycareersfuture.gov.sg/v2/jobs"
    keep_partial = True   # API hay trả 503 ở các trang sau; tin sắp mới nhất trước nên giữ phần đã đọc

    def crawl(self):
        for page in range(self.max_pages):
            data = self.get(self.api, params={"limit": PAGE, "page": page, "sortBy": "new_posting_date",
                                              "categories": "Information Technology"}).json()
            for job in data["results"]:
                yield self._record(job)
            if len(data["results"]) < PAGE:
                break

    def _record(self, job):
        meta, salary = job.get("metadata") or {}, job.get("salary") or {}
        districts = (job.get("address") or {}).get("districts") or []
        place = "; ".join(f"{d.get('location')}, Singapore" for d in districts if d.get("location")) or "Singapore"
        salary_raw = None
        if salary.get("maximum"):
            period = ((salary.get("type") or {}).get("salaryType") or "Monthly").lower()
            salary_raw = f"{salary.get('minimum') or salary['maximum']} - {salary['maximum']} SGD/{period}"
        arrangements = " ".join(str(a) for a in job.get("flexibleWorkArrangements") or []).lower()
        return self.record(
            external_id=job["uuid"],
            url=meta.get("jobDetailsUrl") or f"https://www.mycareersfuture.gov.sg/job/{job['uuid']}",
            title=job["title"],
            company=(job.get("postedCompany") or {}).get("name"),
            location_raw=place,
            work_type="hybrid" if "home" in arrangements else None,
            salary_raw=salary_raw,
            description=html_to_text(job.get("description")),
            posted_date=(meta.get("newPostingDate") or "")[:10] or None,
        )
