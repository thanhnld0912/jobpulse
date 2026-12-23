"""Lớp cha cho mọi crawler (người A phụ trách).

Một crawler mới chỉ cần kế thừa BaseCrawler, đặt `name` và viết hàm `crawl()` trả về các bản ghi
tạo bằng `self.record(...)`. BaseCrawler lo phần còn lại: kiểm tra robots.txt, nghỉ giữa các request,
thử lại khi lỗi, ghi file và nhật ký.
"""
import csv
import gzip
import html
import json
import time
import urllib.robotparser
from datetime import datetime
from urllib.parse import urlsplit

import requests
from bs4 import BeautifulSoup

from jobpulse.contract import CRAWLED_DIR, RECORD_FIELDS, RUNS_LOG


def html_to_text(raw):
    """Bỏ thẻ HTML, giữ xuống dòng."""
    if not raw:
        return None
    return BeautifulSoup(html.unescape(raw), "html.parser").get_text("\n", strip=True)


class BaseCrawler:
    name = "base"
    user_agent = "JobPulse/0.1 (student project, non-commercial)"
    delay = 3.0        # giây nghỉ giữa 2 request
    # True: lỗi giữa chừng thì vẫn giữ các trang đã đọc được. Chỉ bật cho nguồn sắp tin mới nhất trước,
    # vì khi đó phần lấy được là tin mới nhất, còn tin cũ hơn đã có trong file của các ngày trước.
    keep_partial = False
    retries = 5        # máy chủ bận (429, 5xx) thường hết sau vài chục giây: chờ 6, 12, 24, 48 giây rồi thử lại

    def __init__(self, max_pages=10):
        self.max_pages = max_pages
        self.session = requests.Session()
        self.session.headers["User-Agent"] = self.user_agent
        self._robots = {}
        self._last_request = 0.0
        self.started_at = None

    # ------------------------------------------------------------ HTTP
    def allowed(self, url):
        """True nếu robots.txt của trang cho phép đọc url này."""
        parts = urlsplit(url)
        host = f"{parts.scheme}://{parts.netloc}"
        if host not in self._robots:
            parser = urllib.robotparser.RobotFileParser()
            try:
                response = self.session.get(host + "/robots.txt", timeout=20)
                parser.parse(response.text.splitlines() if response.status_code == 200 else [])
            except requests.RequestException:
                parser.parse([])
            self._robots[host] = parser
        return self._robots[host].can_fetch(self.user_agent, url)

    def get(self, url, **kwargs):
        """GET có kiểm tra robots.txt, nghỉ `delay` giây và thử lại khi lỗi mạng, 429 hoặc 5xx."""
        return self._request("GET", url, **kwargs)

    def post(self, url, **kwargs):
        """POST (ví dụ gọi API tìm kiếm nhận JSON), cùng quy tắc như get()."""
        return self._request("POST", url, **kwargs)

    def _request(self, method, url, **kwargs):
        if not self.allowed(url):
            raise PermissionError(f"robots.txt không cho phép đọc {url}")
        for attempt in range(1, self.retries + 1):
            wait = self.delay - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()
            try:
                response = self.session.request(method, url, timeout=30, **kwargs)
            except requests.RequestException:
                if attempt == self.retries:
                    raise
            else:
                if response.status_code != 429 and response.status_code < 500:
                    response.raise_for_status()   # 4xx khác (403, 404...): báo lỗi ngay, không thử lại
                    return response
                if attempt == self.retries:
                    response.raise_for_status()
            time.sleep(self.delay * 2 ** attempt)

    # ------------------------------------------------------------ bản ghi
    def record(self, **fields):
        unknown = set(fields) - set(RECORD_FIELDS)
        if unknown:
            raise ValueError(f"Trường không có trong contract: {unknown}")
        rec = {field: fields.get(field) for field in RECORD_FIELDS}
        rec["source"], rec["crawled_at"] = self.name, self.started_at
        if not rec["external_id"] or not rec["title"]:
            raise ValueError("Bản ghi thiếu external_id hoặc title")
        rec["external_id"] = str(rec["external_id"])
        return rec

    def crawl(self):
        """Trả về (yield) từng bản ghi. Lớp con phải viết hàm này."""
        raise NotImplementedError(f"Crawler {self.name} chưa viết hàm crawl()")

    # ------------------------------------------------------------ chạy
    def run(self):
        """Crawl, ghi data/crawled/<name>/<ngày>.jsonl.gz (nén cho nhẹ) và một dòng vào runs.csv. Trả về số tin."""
        self.started_at = datetime.now().astimezone().isoformat(timespec="seconds")
        records, error = {}, None
        try:
            for rec in self.crawl():
                records[rec["external_id"]] = rec
        except NotImplementedError:
            raise
        except Exception as exc:   # vẫn ghi nhật ký rồi báo lỗi tiếp
            error = f"{type(exc).__name__}: {exc}"

        out = CRAWLED_DIR / self.name / f"{self.started_at[:10]}.jsonl.gz"
        # Lỗi giữa chừng thì không ghi file: thiếu tin sẽ bị hiểu nhầm là tin đã đóng. Trừ nguồn keep_partial,
        # và cả khi đó cũng không ghi đè một file đầy đủ đã crawl trước đó trong ngày.
        partial = error is not None and self.keep_partial and records and not out.exists()
        if records and (error is None or partial):
            out.parent.mkdir(parents=True, exist_ok=True)
            with gzip.open(out, "wt", encoding="utf-8") as f:
                for rec in records.values():
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self._log(len(records), error, "partial" if partial else None)
        if error and not partial:
            raise RuntimeError(error)
        if partial:
            print(f"{self.name}: lỗi giữa chừng, giữ {len(records)} tin đã đọc được ({error})")
        return len(records)

    def _log(self, count, error, status=None):
        RUNS_LOG.parent.mkdir(parents=True, exist_ok=True)
        new_file = not RUNS_LOG.exists()
        with open(RUNS_LOG, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if new_file:
                writer.writerow(["source", "started_at", "finished_at", "jobs", "status", "error"])
            finished = datetime.now().astimezone().isoformat(timespec="seconds")
            writer.writerow([self.name, self.started_at, finished, count, status or ("error" if error else "ok"), error or ""])
