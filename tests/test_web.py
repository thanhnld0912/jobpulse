"""Test web (người D). Cần data/jobpulse.db; Admin chạy trên bản sao nhỏ nên không đụng database thật."""
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path
from urllib.parse import quote

try:
    from web.app import ROLE_BY_SLUG, create_app, fmt_change, fmt_money, safe_url
except ImportError:   # máy chưa cài Flask
    create_app = None
from jobpulse import crud
from jobpulse.contract import DB_PATH, REGIONS

PAGES = ["/", "/?region=vn", "/?data=history", "/?data=history&region=vn&days=3", "/?region=abc&days=x", "/nghe",
         "/ky-nang", "/ky-nang?role=Data&region=vn", "/viet-nam", "/viet-nam?method=snapshot", "/nguon-du-lieu", "/viz/",
         "/admin", "/admin/vietnamworks", "/api/nghe-dang-len?region=vn"]


@unittest.skipIf(create_app is None, "chưa cài flask")
class FormatTest(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(fmt_change(-0.0321), "−3,2%")
        self.assertEqual(fmt_change(None), "–")
        self.assertEqual(fmt_money(34_000_000), "34 tr")
        self.assertEqual(fmt_money(156000, "USD/năm"), "$156,000")

    def test_safe_url(self):
        self.assertIsNone(safe_url("javascript:alert(1)"))
        self.assertEqual(safe_url("https://a.vn"), "https://a.vn")


@unittest.skipIf(create_app is None or not DB_PATH.exists(), "cần flask và data/jobpulse.db")
class PagesTest(unittest.TestCase):
    def setUp(self):
        self.client = create_app(read_only=True).test_client()

    def test_pages(self):
        roles = [f"/nghe/{slug}{q}" for slug in ROLE_BY_SLUG for q in ("", "?region=vn")]
        regions = [f"/?region={quote(r)}" for r in REGIONS]
        for path in PAGES + roles + regions:
            with self.subTest(path):
                with self.client.get(path) as response:
                    self.assertEqual(response.status_code, 200)

    def test_not_found(self):
        self.assertEqual(self.client.get("/nghe/khong-co").status_code, 404)
        self.assertEqual(self.client.get("/viz/build_data.py").status_code, 404)

    def test_read_only_blocks_writes(self):
        self.assertEqual(self.client.post("/admin/vietnamworks/xoa").status_code, 403)


@unittest.skipIf(create_app is None, "chưa cài flask")
class AdminTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "test.db"
        con = sqlite3.connect(self.path)
        con.executescript("""
            CREATE TABLE jobs (id INTEGER PRIMARY KEY, source TEXT, location_raw TEXT, region TEXT, last_seen TEXT);
            CREATE TABLE job_skills (job_id INTEGER, skill_id INTEGER);""")
        crud.seed_sources(con)
        con.execute("INSERT INTO jobs VALUES (1, 'remotive', NULL, 'Remote', '2026-12-24')")
        con.commit()
        con.close()
        self.client = create_app(self.path, read_only=False).test_client()
        html = self.client.get("/admin").get_data(as_text=True)
        self.csrf = re.search(r'name="csrf" value="(\w+)"', html).group(1)

    def post(self, path, **form):
        return self.client.post(path, data={"csrf": self.csrf, **form}, follow_redirects=True).get_data(as_text=True)

    def source(self, name):
        con = crud.connect(self.path)
        try:
            return crud.get_source(con, name)
        finally:
            con.close()

    def test_create_update_delete(self):
        self.post("/admin/them", name="itviec", label="ITviec", default_region="Khác", active="1")
        self.assertEqual(self.source("itviec")["label"], "ITviec")
        self.post("/admin/itviec/sua", label="ITviec VN", default_region="Hà Nội")
        self.assertEqual((self.source("itviec")["label"], self.source("itviec")["active"]), ("ITviec VN", False))
        self.post("/admin/itviec/xoa")
        self.assertIsNone(self.source("itviec"))

    def test_errors_are_shown(self):
        self.assertIn("Đã có nguồn", self.post("/admin/them", name="remotive", label="x", default_region="Khác"))
        self.assertIn("còn 1 tin", self.post("/admin/remotive/xoa"))
        self.assertIsNotNone(self.source("remotive"))
        self.post("/admin/remotive/xoa", delete_jobs="1")
        self.assertIsNone(self.source("remotive"))

    def test_csrf_required(self):
        self.assertEqual(self.client.post("/admin/jobicy/xoa").status_code, 400)
        self.assertIsNotNone(self.source("jobicy"))


if __name__ == "__main__":
    unittest.main()
