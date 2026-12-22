"""Test hàm thêm/sửa/xoá nguồn (jobpulse/crud.py). Chạy: python -m unittest -v"""
import sqlite3
import unittest

import build_db
from jobpulse import crud


def make_db():
    """Database trong bộ nhớ có đúng cấu trúc của build_db.py, kèm 3 tin mẫu."""
    con = sqlite3.connect(":memory:")
    con.execute("PRAGMA foreign_keys = ON")
    crud.seed_sources(con)
    con.executescript(build_db.SCHEMA)
    con.execute("INSERT INTO skills VALUES (1, 'Python')")
    jobs = [(1, "arbeitnow", "a1", "Data Engineer", "Berlin, Germany"),
            (2, "arbeitnow", "a2", "Backend Developer", None),
            (3, "remotive", "r1", "QA Engineer", None)]
    for job_id, source, ext, title, location in jobs:
        con.execute("INSERT INTO jobs (id, source, external_id, title, role, level, region, location_raw,"
                    " first_seen, last_seen) VALUES (?,?,?,?, 'Software', 'Không ghi rõ', ?, ?, '2026-12-20', '2026-12-21')",
                    (job_id, source, ext, title, "Châu Âu" if source == "arbeitnow" else "Remote", location))
    con.execute("INSERT INTO job_skills VALUES (1, 1)")
    con.commit()
    return con


class SeedTest(unittest.TestCase):
    def test_seed_has_known_sources_with_label_and_region(self):
        con = make_db()
        names = [s["name"] for s in crud.list_sources(con)]
        self.assertEqual(names, sorted(crud.SOURCE_INFO))
        arbeitnow = crud.get_source(con, "arbeitnow")
        self.assertEqual((arbeitnow["label"], arbeitnow["default_region"], arbeitnow["jobs"]), ("Arbeitnow", "Châu Âu", 2))
        self.assertEqual(arbeitnow["last_seen"], "2026-12-21")

    def test_seed_adds_unknown_crawled_source(self):
        con = sqlite3.connect(":memory:")
        crud.seed_sources(con, {"newsite"})
        self.assertEqual(crud.default_regions(con)["newsite"], "Khác")
        self.assertEqual(crud.default_regions(con)["jobtech"], crud.SOURCE_DEFAULT_REGION.get("jobtech", "Khác"))

    def test_seed_twice_does_not_duplicate(self):
        con = make_db()
        crud.seed_sources(con)
        self.assertEqual(len(crud.list_sources(con)), len(crud.SOURCE_INFO))


class CreateTest(unittest.TestCase):
    def setUp(self):
        self.con = make_db()

    def test_create_and_get(self):
        created = crud.create_source(self.con, "itviec", label="ITviec", url="https://itviec.com",
                                     default_region="Việt Nam khác", active=False, note="403")
        self.assertEqual(created, {"name": "itviec", "label": "ITviec", "url": "https://itviec.com",
                                   "default_region": "Việt Nam khác", "active": False, "note": "403",
                                   "jobs": 0, "last_seen": None})
        self.assertEqual(crud.get_source(self.con, "itviec"), created)

    def test_create_defaults(self):
        created = crud.create_source(self.con, "careerviet")
        self.assertEqual((created["label"], created["default_region"], created["active"]), ("careerviet", "Khác", True))

    def test_create_is_committed(self):
        crud.create_source(self.con, "itviec")
        self.con.rollback()
        self.assertIsNotNone(crud.get_source(self.con, "itviec"))

    def test_create_duplicate_fails(self):
        with self.assertRaisesRegex(crud.SourceError, "Đã có"):
            crud.create_source(self.con, "arbeitnow")

    def test_create_rejects_bad_values(self):
        bad = [dict(name="IT Viec"), dict(name="x"), dict(name="1abc"), dict(name=None),
               dict(name="itviec", default_region="Sao Hoả"), dict(name="itviec", url="itviec.com"),
               dict(name="itviec", label="   "), dict(name="itviec", active="yes")]
        for kwargs in bad:
            with self.subTest(kwargs=kwargs), self.assertRaises(crud.SourceError):
                crud.create_source(self.con, **kwargs)
        self.assertIsNone(crud.get_source(self.con, "itviec"))

    def test_source_error_is_value_error(self):
        self.assertTrue(issubclass(crud.SourceError, ValueError))


class UpdateTest(unittest.TestCase):
    def setUp(self):
        self.con = make_db()

    def test_update_fields(self):
        updated = crud.update_source(self.con, "remotive", label="Remotive.com", active=False, note=" tạm dừng ")
        self.assertEqual((updated["label"], updated["active"], updated["note"]), ("Remotive.com", False, "tạm dừng"))
        self.assertEqual(crud.list_sources(self.con, active_only=True)[0]["name"], "arbeitnow")
        self.assertNotIn("remotive", [s["name"] for s in crud.list_sources(self.con, active_only=True)])

    def test_clear_url_and_note(self):
        updated = crud.update_source(self.con, "remotive", url="", note="")
        self.assertEqual((updated["url"], updated["note"]), (None, None))

    def test_change_region_reclassifies_only_jobs_without_clear_location(self):
        updated = crud.update_source(self.con, "arbeitnow", default_region="Remote")
        self.assertEqual(updated["jobs_reclassified"], 1)
        regions = dict(self.con.execute("SELECT external_id, region FROM jobs WHERE source = 'arbeitnow'"))
        self.assertEqual(regions, {"a1": "Châu Âu", "a2": "Remote"})   # a1 ghi Berlin nên giữ nguyên

    def test_update_without_changes_returns_source(self):
        self.assertEqual(crud.update_source(self.con, "remotive")["jobs_reclassified"], 0)

    def test_update_missing_source_fails(self):
        with self.assertRaisesRegex(crud.SourceError, "Không có nguồn"):
            crud.update_source(self.con, "khongco", label="X")

    def test_update_rejects_rename_and_unknown_field(self):
        with self.assertRaises(crud.SourceError):
            crud.update_source(self.con, "remotive", name="remotive2")
        with self.assertRaises(crud.SourceError):
            crud.update_source(self.con, "remotive", color="red")

    def test_update_bad_region_changes_nothing(self):
        with self.assertRaises(crud.SourceError):
            crud.update_source(self.con, "remotive", label="Mới", default_region="Mars")
        self.assertEqual(crud.get_source(self.con, "remotive")["label"], "Remotive")


class DeleteTest(unittest.TestCase):
    def setUp(self):
        self.con = make_db()

    def test_delete_empty_source(self):
        self.assertEqual(crud.delete_source(self.con, "jobicy"), 0)
        self.assertIsNone(crud.get_source(self.con, "jobicy"))

    def test_delete_source_with_jobs_needs_confirmation(self):
        with self.assertRaisesRegex(crud.SourceError, "còn 2 tin"):
            crud.delete_source(self.con, "arbeitnow")
        self.assertEqual(crud.get_source(self.con, "arbeitnow")["jobs"], 2)

    def test_delete_with_jobs_removes_jobs_and_skills(self):
        self.assertEqual(crud.delete_source(self.con, "arbeitnow", delete_jobs=True), 2)
        self.assertIsNone(crud.get_source(self.con, "arbeitnow"))
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0], 1)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM job_skills").fetchone()[0], 0)

    def test_delete_original_keeps_duplicate_from_other_source(self):
        # Tin 3 (remotive) là bản trùng của tin 2 (arbeitnow): xoá arbeitnow thì tin 3 thành tin gốc
        self.con.execute("UPDATE jobs SET duplicate_of = 2 WHERE id = 3")
        crud.delete_source(self.con, "arbeitnow", delete_jobs=True)
        self.assertEqual(self.con.execute("SELECT id, duplicate_of FROM jobs").fetchall(), [(3, None)])
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM jobs_unique").fetchone()[0], 1)

    def test_delete_missing_source_fails(self):
        with self.assertRaises(crud.SourceError):
            crud.delete_source(self.con, "khongco")

    def test_jobs_need_existing_source(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute("INSERT INTO jobs (source, external_id, title, role, level, region, first_seen, last_seen)"
                             " VALUES ('khongco', 'x', 't', 'Khác', 'Không ghi rõ', 'Khác', '2026-12-21', '2026-12-21')")

    def test_create_then_delete_round_trip(self):
        crud.create_source(self.con, "itviec")
        crud.delete_source(self.con, "itviec")
        self.assertEqual(len(crud.list_sources(self.con)), len(crud.SOURCE_INFO))


if __name__ == "__main__":
    unittest.main()
