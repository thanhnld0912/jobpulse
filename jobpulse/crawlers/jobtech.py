"""JobTech (Thụy Điển): API dữ liệu mở của cơ quan việc làm Thụy Điển (Arbetsförmedlingen).

Tài liệu: https://jobsearch.api.jobtechdev.se  (dữ liệu mở, không cần khóa)
Chỉ lấy ngành Data/IT (occupation-field apaJ_2ja_LuF), mới nhất trước, 100 tin mỗi trang.
Tin viết bằng tiếng Thụy Điển hoặc tiếng Anh. Lương thường ghi bằng chữ, ít khi có số.
"""
from jobpulse.crawlers.base import BaseCrawler

IT_FIELD = "apaJ_2ja_LuF"
PAGE = 100


class JobTechCrawler(BaseCrawler):
    name = "jobtech"
    api = "https://jobsearch.api.jobtechdev.se/search"

    def crawl(self):
        for page in range(self.max_pages):
            data = self.get(self.api, params={"occupation-field": IT_FIELD, "sort": "pubdate-desc",
                                              "limit": PAGE, "offset": page * PAGE}).json()
            for job in data["hits"]:
                yield self._record(job)
            if (page + 1) * PAGE >= min(data["total"]["value"], 2000):   # API chỉ cho offset tới 2000
                break

    def _record(self, job):
        address = job.get("workplace_address") or {}
        place = ", ".join(p for p in (address.get("municipality"), address.get("region"),
                                      address.get("country") or "Sverige") if p)
        model = ((job.get("workplace_model") or {}).get("label") or "").lower()
        work_type = "remote" if "distans" in model or "remote" in model else "hybrid" if "hybrid" in model else None
        return self.record(
            external_id=job["id"],
            url=job.get("webpage_url"),
            title=job["headline"],
            company=(job.get("employer") or {}).get("name"),
            location_raw=place,
            work_type=work_type,
            salary_raw=job.get("salary_description"),
            description=(job.get("description") or {}).get("text"),
            posted_date=(job.get("publication_date") or "")[:10] or None,
        )
