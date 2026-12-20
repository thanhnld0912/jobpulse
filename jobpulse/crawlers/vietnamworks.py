"""VietnamWorks: nguồn tin Việt Nam chính của nhóm.

Trang vietnamworks.com lấy dữ liệu từ API tìm kiếm ms.vietnamworks.com (POST, trả JSON). Crawler gọi thẳng
API này, nên không phải đọc HTML và ít request hơn (100 tin/request).
- robots.txt của www.vietnamworks.com không cấm trang tìm việc; ms.vietnamworks.com không có robots.txt
  (kiểm tra ngày 20/12/2026).
- Ngày đăng lấy từ `approvedOn` (ngày tin được duyệt), là ngày thật chứ không phải suy ra.
- Lương lấy từ `prettySalary`, ví dụ "$ 1,000-1,500 /tháng"; "Thương lượng" nghĩa là không ghi lương.

Crawl 2 lượt, gộp theo jobId:
1. Toàn bộ tin thuộc nhóm ngành IT (jobFunction parentId = 5), khoảng 550 tin vào ngày 20/12.
2. 5 từ khóa của mốc tháng 11 (vn_baseline_nov), để so tháng 12 với tháng 11 trên cùng cách tìm.
   Lượt này có cả tin không phải IT (ví dụ "Data Analyst" ra tin ngân hàng); normalize sẽ xếp chúng vào "Khác".
"""
from jobpulse.crawlers.base import BaseCrawler, html_to_text

IT_FUNCTION_ID = 5
BASELINE_KEYWORDS = ("Data Analyst", "AI Engineer", "Data Engineer", "Database Administrator", "Data Scientist")


class VietnamWorksCrawler(BaseCrawler):
    name = "vietnamworks"
    api = "https://ms.vietnamworks.com/job-search/v1.0/search"
    per_page = 100

    def search(self, query="", filters=()):
        """Trả về từng tin của một lượt tìm, đi hết các trang (tối đa max_pages)."""
        for page in range(self.max_pages):
            body = {"query": query, "filter": list(filters), "page": page, "hitsPerPage": self.per_page}
            data = self.post(self.api, json=body).json()
            yield from data.get("data") or []
            if page + 1 >= data["meta"]["nbPages"]:
                break

    def crawl(self):
        it_filter = {"field": "jobFunction", "value": f'[{{"parentId":{IT_FUNCTION_ID},"childrenIds":[-1]}}]'}
        searches = [self.search(filters=[it_filter])] + [self.search(query=k) for k in BASELINE_KEYWORDS]
        seen = set()
        for jobs in searches:
            for job in jobs:
                if job["jobId"] in seen:
                    continue
                seen.add(job["jobId"])
                yield self.to_record(job)

    def to_record(self, job):
        # Tên thành phố có sẵn (cityNameVI) rõ hơn địa chỉ, vì địa chỉ nhiều khi không ghi thành phố
        cities = dict.fromkeys(loc.get("cityNameVI") or loc.get("address") for loc in job.get("workingLocations") or [])
        location = "; ".join(filter(None, cities)) or job.get("address") or ""
        skills = ", ".join(s["skillName"] for s in job.get("skills") or [] if s.get("skillName"))
        parts = [html_to_text(job.get("jobDescription")), html_to_text(job.get("jobRequirement")),
                 f"Kỹ năng: {skills}" if skills else None]
        return self.record(
            external_id=job["jobId"],
            url=job.get("jobUrl"),
            title=job["jobTitle"].strip(),
            company=job.get("companyName"),
            location_raw=location,
            salary_raw=job.get("prettySalary") if job.get("isSalaryVisible") else None,
            description="\n".join(filter(None, parts)) or None,
            posted_date=(job.get("approvedOn") or job.get("createdOn") or "")[:10] or None,
        )
