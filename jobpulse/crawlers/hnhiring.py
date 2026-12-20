"""Hacker News "Who is hiring?": bài đăng hằng tháng, mỗi bình luận là một tin tuyển dụng (phần lớn ở Mỹ).

Đọc qua API công khai của HN Algolia (https://hn.algolia.com/api), không cần khóa.
Dòng đầu mỗi tin thường có dạng "Công ty | Vị trí | Địa điểm | REMOTE/ONSITE | Lương".
max_pages = số tháng gần nhất cần lấy (mặc định lấy 1 tháng nếu chạy hằng ngày là đủ).
"""
import re

from jobpulse.crawlers.base import BaseCrawler, html_to_text

SEARCH = "https://hn.algolia.com/api/v1/search_by_date"
ITEM = "https://hn.algolia.com/api/v1/items/{}"
MONEY = re.compile(r"[$€£]\s?\d|\d+\s?k\b|\bUSD\b|\bEUR\b", re.I)
WORK = re.compile(r"\b(remote|hybrid|on-?site|in[- ]office)\b", re.I)
ROLE = re.compile(r"engineer|developer|scientist|designer|manager|lead|architect|analyst|devops|sre\b|founding|cto\b|head of|director|researcher|programmer|intern", re.I)


class HNHiringCrawler(BaseCrawler):
    name = "hnhiring"

    def crawl(self):
        months = min(self.max_pages, 3)
        stories = self.get(SEARCH, params={"tags": "story,author_whoishiring", "hitsPerPage": 10}).json()["hits"]
        stories = [s for s in stories if s["title"].startswith("Ask HN: Who is hiring?")][:months]
        for story in stories:
            thread = self.get(ITEM.format(story["objectID"])).json()
            for comment in thread.get("children", []):
                if comment.get("text") and comment.get("author"):
                    yield self._record(comment)

    def _record(self, comment):
        text = html_to_text(comment["text"])
        header = text.split("\n", 1)[0]
        parts = [p.strip() for p in header.split("|") if p.strip()]
        company = parts[0] if len(parts) > 1 else None
        rest = parts[1:]
        # Vị trí thường ở cột 2 nhưng có tin đảo thứ tự, nên ưu tiên cột có chữ như "engineer"
        title = next((p for p in rest if ROLE.search(p)), rest[0] if rest else header)
        rest = [p for p in rest if p is not title]
        places = [p for p in rest if not MONEY.search(p) and not WORK.fullmatch(p) and "http" not in p
                  and not ROLE.search(p)]
        work = WORK.search(header)
        work_type = None
        if work:
            word = work.group(1).lower()
            work_type = "remote" if word == "remote" else "hybrid" if word == "hybrid" else "onsite"
        return self.record(
            external_id=comment["id"],
            url=f"https://news.ycombinator.com/item?id={comment['id']}",
            title=title[:200],
            company=company,
            location_raw="; ".join(places)[:200] or None,
            work_type=work_type,
            salary_raw=next((p for p in rest if MONEY.search(p)), None),
            description=text,
            posted_date=(comment.get("created_at") or "")[:10] or None,
        )
