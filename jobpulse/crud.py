"""Thêm, sửa, xoá nguồn dữ liệu (người B phụ trách). Trang Admin của D gọi các hàm ở đây, không tự viết SQL.

    from jobpulse import crud
    con = crud.connect()
    crud.list_sources(con)
    crud.create_source(con, "itviec", label="ITviec", url="https://itviec.com", default_region="Việt Nam khác")
    crud.update_source(con, "itviec", active=False, note="403 từ 20/12")
    crud.delete_source(con, "itviec")

Mỗi hàm tự commit (hoặc tự huỷ nếu lỗi). Dữ liệu sai thì báo SourceError (là ValueError), web bắt lỗi này
và hiện thông báo cho người dùng; thông báo viết bằng tiếng Việt nên hiện thẳng được.

Lưu ý: build_db.py tạo lại database từ đầu, nên thay đổi làm qua Admin mất sau lần build tiếp theo.
Muốn giữ lâu dài (ví dụ thêm nguồn mới) thì thêm vào SOURCE_INFO bên dưới và SOURCE_DEFAULT_REGION trong contract.py.
"""
import re
import sqlite3

from jobpulse.contract import DB_PATH, REGIONS, SOURCE_DEFAULT_REGION
from jobpulse.normalize import classify_region

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
    name TEXT PRIMARY KEY,                 -- tên dùng trong data/crawled/<name>/ và cột jobs.source
    label TEXT NOT NULL,                   -- tên hiển thị
    url TEXT,                              -- trang chủ của nguồn, để ghi nguồn
    default_region TEXT NOT NULL,          -- vùng khi tin không ghi địa điểm đọc được
    active INTEGER NOT NULL DEFAULT 1,     -- 0: đã dừng crawl (vẫn giữ tin cũ)
    note TEXT
);
"""

# Nguồn có sẵn khi build_db tạo database: tên -> (tên hiển thị, trang chủ)
SOURCE_INFO = {
    "vietnamworks": ("VietnamWorks", "https://www.vietnamworks.com"),
    "arbeitnow": ("Arbeitnow", "https://www.arbeitnow.com"),
    "remotive": ("Remotive", "https://remotive.com"),
    "remoteok": ("Remote OK", "https://remoteok.com"),
    "jobicy": ("Jobicy", "https://jobicy.com"),
    "himalayas": ("Himalayas", "https://himalayas.app"),
    "jobtech": ("Arbetsförmedlingen / JobTech", "https://jobsearch.api.jobtechdev.se"),
    "mycareersfuture": ("MyCareersFuture", "https://www.mycareersfuture.gov.sg"),
    "hnhiring": ("HN Who is hiring", "https://news.ycombinator.com"),
}

FIELDS = ("label", "url", "default_region", "active", "note")
_NAME_RE = re.compile(r"[a-z][a-z0-9_]{1,39}")


class SourceError(ValueError):
    """Dữ liệu nguồn không hợp lệ, hoặc thao tác không làm được (trùng tên, không có, còn tin)."""


def connect(path=DB_PATH):
    """Kết nối đọc/ghi tới jobpulse.db, có bật khoá ngoại."""
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys = ON")
    return con


def _clean(changes):
    """Kiểm tra và chuẩn hoá các trường; trả về dict chỉ gồm trường đã cho."""
    unknown = set(changes) - set(FIELDS)
    if unknown:
        raise SourceError(f"Không có trường {', '.join(sorted(unknown))}. Chỉ sửa được: {', '.join(FIELDS)}")
    out = {}
    for key, value in changes.items():
        if isinstance(value, str):
            value = value.strip()
        if key == "label":
            if not value:
                raise SourceError("Tên hiển thị không được để trống")
        elif key == "url":
            value = value or None
            if value and not re.match(r"https?://\S+$", value):
                raise SourceError(f"Link phải bắt đầu bằng http:// hoặc https://, nhận được {value!r}")
        elif key == "default_region":
            if value not in REGIONS:
                raise SourceError(f"Vùng {value!r} không hợp lệ. Chọn một trong: {', '.join(REGIONS)}")
        elif key == "active":
            if value not in (True, False, 0, 1):
                raise SourceError("active phải là True/False")
            value = int(value)
        elif key == "note":
            value = value or None
        out[key] = value
    return out


def _check_name(name):
    if not isinstance(name, str) or not _NAME_RE.fullmatch(name):
        raise SourceError("Tên nguồn chỉ gồm chữ thường không dấu, số và '_', bắt đầu bằng chữ, dài 2-40 ký tự,"
                          f" ví dụ 'itviec'. Nhận được {name!r}")


def _row(con, name):
    row = con.execute("""
        SELECT s.name, s.label, s.url, s.default_region, s.active, s.note,
               (SELECT COUNT(*) FROM jobs j WHERE j.source = s.name) AS jobs,
               (SELECT MAX(last_seen) FROM jobs j WHERE j.source = s.name) AS last_seen
        FROM sources s WHERE s.name = ?""", (name,)).fetchone()
    if row is None:
        return None
    out = dict(zip(("name", "label", "url", "default_region", "active", "note", "jobs", "last_seen"), row))
    out["active"] = bool(out["active"])
    return out


def get_source(con, name):
    """Một nguồn dạng dict (kèm số tin và ngày gần nhất thấy tin), hoặc None nếu không có."""
    return _row(con, name)


def list_sources(con, active_only=False):
    """Mọi nguồn, sắp theo tên: [{name, label, url, default_region, active, note, jobs, last_seen}, ...]"""
    sql = "SELECT name FROM sources" + (" WHERE active = 1" if active_only else "") + " ORDER BY name"
    return [_row(con, name) for (name,) in con.execute(sql).fetchall()]


def create_source(con, name, label=None, url=None, default_region="Khác", active=True, note=None):
    """Thêm nguồn mới. Báo SourceError nếu tên sai dạng, trùng, hoặc trường không hợp lệ."""
    _check_name(name)
    fields = _clean({"label": label or name, "url": url, "default_region": default_region,
                     "active": active, "note": note})
    try:
        with con:
            con.execute("INSERT INTO sources (name, label, url, default_region, active, note) VALUES (?,?,?,?,?,?)",
                        (name, *(fields[k] for k in FIELDS)))
    except sqlite3.IntegrityError:
        raise SourceError(f"Đã có nguồn {name!r}") from None
    return _row(con, name)


def update_source(con, name, /, **changes):
    """Sửa các trường trong FIELDS. Không đổi được tên vì tên gắn với thư mục data/crawled/<name>/.

    Đổi default_region thì xếp lại vùng cho các tin của nguồn đó (tin ghi địa điểm rõ thì giữ nguyên).
    Trả về nguồn sau khi sửa, thêm khoá "jobs_reclassified" = số tin đổi vùng.
    """
    if "name" in changes:
        raise SourceError("Không đổi được tên nguồn; hãy thêm nguồn mới rồi xoá nguồn cũ")
    fields = _clean(changes)
    if _row(con, name) is None:
        raise SourceError(f"Không có nguồn {name!r}")
    moved = 0
    with con:
        if fields:
            assignments = ", ".join(f"{key} = ?" for key in fields)
            con.execute(f"UPDATE sources SET {assignments} WHERE name = ?", (*fields.values(), name))
        if "default_region" in fields:
            rows = con.execute("SELECT id, location_raw, region FROM jobs WHERE source = ?", (name,)).fetchall()
            updates = [(new, job_id) for job_id, location, old in rows
                       if (new := classify_region(location, fields["default_region"])) != old]
            con.executemany("UPDATE jobs SET region = ? WHERE id = ?", updates)
            moved = len(updates)
    return {**_row(con, name), "jobs_reclassified": moved}


def delete_source(con, name, delete_jobs=False):
    """Xoá nguồn. Nếu nguồn còn tin thì phải truyền delete_jobs=True để xoá cả tin (và kỹ năng của tin).

    Muốn dừng crawl mà vẫn giữ tin cũ thì dùng update_source(con, name, active=False).
    Trả về số tin đã xoá.
    """
    source = _row(con, name)
    if source is None:
        raise SourceError(f"Không có nguồn {name!r}")
    if source["jobs"] and not delete_jobs:
        raise SourceError(f"Nguồn {name!r} còn {source['jobs']:,} tin. Xoá cả tin (delete_jobs=True)"
                          " hoặc chỉ tắt nguồn (active=False)")
    with con:
        con.execute("DELETE FROM job_skills WHERE job_id IN (SELECT id FROM jobs WHERE source = ?)", (name,))
        deleted = con.execute("DELETE FROM jobs WHERE source = ?", (name,)).rowcount
        con.execute("DELETE FROM sources WHERE name = ?", (name,))
    return deleted


def seed_sources(con, names=()):
    """build_db.py gọi: tạo bảng và thêm các nguồn trong SOURCE_INFO cùng mọi nguồn có trong `names`."""
    con.executescript(SCHEMA)
    for name in sorted(set(SOURCE_INFO) | set(names)):
        label, url = SOURCE_INFO.get(name, (name, None))
        con.execute("INSERT OR IGNORE INTO sources (name, label, url, default_region) VALUES (?,?,?,?)",
                    (name, label, url, SOURCE_DEFAULT_REGION.get(name, "Khác")))


def default_regions(con):
    """{tên nguồn: vùng mặc định}, build_db.py dùng khi xếp vùng cho tin."""
    return dict(con.execute("SELECT name, default_region FROM sources").fetchall())
