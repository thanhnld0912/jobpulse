"""Saramin (Hàn Quốc): trang việc làm lớn nhất Hàn Quốc, đọc trang kết quả tìm kiếm.

robots.txt cho phép /zf_user/search/recruit (trang tìm kiếm) và /zf_user/jobs/relay/view (trang tin).
Chỉ đọc trang danh sách, không mở từng tin: mỗi tin đã có tiêu đề, công ty, nơi làm, kinh nghiệm
và các thẻ kỹ năng (Java, AI, 웹개발...). Thẻ kỹ năng được ghi vào description để tách kỹ năng.
Saramin có API chính thức (oapi.saramin.co.kr) nhưng phải xin khóa, nên không dùng.
"""
import re

from bs4 import BeautifulSoup

from jobpulse.crawlers.base import BaseCrawler

SEARCH = "https://www.saramin.co.kr/zf_user/search/recruit"
VIEW = "https://www.saramin.co.kr/zf_user/jobs/relay/view?rec_idx={}"
# Từ khóa tìm kiếm (tiếng Hàn): nhà phát triển, dữ liệu, trí tuệ nhân tạo, đám mây, bảo mật
QUERIES = ("개발자", "데이터", "인공지능", "클라우드", "정보보안")
PAGE = 100
MAX_PAGES = 5      # mỗi từ khóa tối đa 5 trang (500 tin mới nhất); trang nặng ~2 MB nên không lấy nhiều hơn
REGISTERED = re.compile(r"등록일\s*(\d{2})/(\d{2})/(\d{2})")   # "등록일 26/12/20" = ngày đăng
MONEY = re.compile(r"만원|연봉|월급")


class SaraminCrawler(BaseCrawler):
    name = "saramin"

    def crawl(self):
        for query in QUERIES:
            for page in range(1, min(self.max_pages, MAX_PAGES) + 1):
                html = self.get(SEARCH, params={"searchword": query, "recruitPage": page,
                                                "recruitPageCount": PAGE, "recruitSort": "reg_dt"}).text
                items = BeautifulSoup(html, "html.parser").select("div.item_recruit")
                for item in items:
                    rec = self._record(item)
                    if rec:
                        yield rec
                if len(items) < PAGE:
                    break

    def _record(self, item):
        job_id, link = item.get("value"), item.select_one("h2.job_tit a")
        if not job_id or not link:
            return None
        conditions = [span.get_text(" ", strip=True) for span in item.select("div.job_condition > span")]
        tags = [a.get_text(strip=True) for a in item.select("div.job_sector a")]
        day = item.select_one("span.job_day")
        # "수정일" là ngày sửa tin, không phải ngày đăng, nên chỉ lấy "등록일"
        match = REGISTERED.search(day.get_text(" ", strip=True)) if day else None
        corp = item.select_one("strong.corp_name a")
        return self.record(
            external_id=job_id,
            url=VIEW.format(job_id),
            title=link.get("title") or link.get_text(strip=True),
            company=corp.get_text(strip=True) if corp else None,
            location_raw=conditions[0] if conditions else None,
            salary_raw=next((c for c in conditions if MONEY.search(c)), None),
            description="\n".join([" · ".join(conditions[1:]), ", ".join(tags)]).strip() or None,
            posted_date=f"20{match[1]}-{match[2]}-{match[3]}" if match else None,
        )
