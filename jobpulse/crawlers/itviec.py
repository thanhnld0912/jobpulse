"""ITviec: trang việc làm chỉ dành cho ngành IT ở Việt Nam.

robots.txt của itviec.com cho phép mọi trang trừ /subscriptions/new (kiểm tra ngày 20/12/2026).
Crawler chỉ đọc trang danh sách https://itviec.com/it-jobs?page=N (20 tin/trang, khoảng 460 tin vào 20/12),
không mở trang chi tiết từng tin, nên mỗi ngày chỉ khoảng 25 request.

Giới hạn của nguồn này (báo cáo phải nêu):
- Lương bị ẩn khi chưa đăng nhập ("Sign in to view salary"), nên salary_raw gần như luôn None.
  Nhóm không đăng nhập để lấy lương.
- Ngày đăng chỉ có dạng "Posted 2 days ago", nên posted_date là ngày ƯỚC LƯỢNG (ngày crawl trừ đi).
- Không có mô tả đầy đủ: description chỉ gồm nhóm nghề ITviec gắn cho tin và các thẻ kỹ năng.
"""
import re
from datetime import date

from bs4 import BeautifulSoup

from jobpulse.crawlers.base import BaseCrawler
from jobpulse.normalize import normalize_work_type, parse_posted_date


class ITviecCrawler(BaseCrawler):
    name = "itviec"
    list_url = "https://itviec.com/it-jobs"
    job_url = "https://itviec.com/it-jobs/{slug}"

    def crawl(self):
        seen = set()
        for page in range(1, self.max_pages + 1):
            soup = BeautifulSoup(self.get(self.list_url, params={"page": page}).text, "html.parser")
            cards = soup.select("div.job-card[data-search--job-selection-job-slug-value]")
            new = [c for c in cards if c["data-search--job-selection-job-slug-value"] not in seen]
            if not new:   # hết trang: trang sau không còn tin mới
                break
            for card in new:
                seen.add(card["data-search--job-selection-job-slug-value"])
                yield self.to_record(card)

    def to_record(self, card):
        slug = card["data-search--job-selection-job-slug-value"]
        title = card.select_one("h3")
        company = card.select_one("span.ims-2 a") or card.select_one("a.logo-employer-card")
        location = card.select_one("div.text-truncate[title]")
        salary = card.select_one("div.salary")
        category = card.select_one("a.text-decoration-dot-underline")
        tags = [t.get_text(strip=True) for t in card.select("a.itag")]

        salary_text = salary.get_text(" ", strip=True) if salary else ""
        work_type = next((normalize_work_type(d.get_text(strip=True)) for d in card.select("div.flex-shrink-0")
                          if normalize_work_type(d.get_text(strip=True))), None)
        parts = [f"Nhóm nghề (ITviec): {category.get_text(strip=True)}" if category else None,
                 f"Kỹ năng: {', '.join(tags)}" if tags else None]
        return self.record(
            external_id=slug,
            url=self.job_url.format(slug=slug),
            title=title.get_text(" ", strip=True),
            company=(company.get_text(strip=True) or company.get("title")) if company else None,
            location_raw=location["title"] if location else "",
            work_type=work_type,
            salary_raw=None if not salary_text or "sign in" in salary_text.lower() else salary_text,
            description="\n".join(filter(None, parts)) or None,
            posted_date=self.posted_date(card),
        )

    def posted_date(self, card):
        """'Posted 2 days ago' -> ngày crawl trừ 2 ngày (ước lượng)."""
        span = card.find("span", string=re.compile(r"Posted", re.I))
        text = " ".join(span.get_text(" ", strip=True).split()) if span else ""
        if re.search(r"minute|second|just now|vừa", text, re.I):
            return self.started_at[:10]
        day, _ = parse_posted_date(text.replace("+", ""), self.started_at or date.today().isoformat())
        return day
