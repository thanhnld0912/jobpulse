"""Đóng gói web để đưa lên Vercel: tạo thư mục web/dist/ chạy độc lập, chỉ cần Flask.

    python build_db.py
    python viz/build_data.py
    python -m web.build_deploy
    cd web/dist && vercel --prod

Khác bản chạy ở máy:
- database bỏ mô tả công việc (thuộc quyền của nhà tuyển dụng) và các cột không dùng, nên nhỏ hơn nhiều;
- model lương được tính sẵn ra JSON, vì pandas + scikit-learn quá nặng cho hàm serverless;
- Admin chỉ cho xem.
web/dist/ không đưa lên GitHub, tạo lại mỗi khi có dữ liệu mới.
"""
import json
import shutil
import sqlite3
import sys

from jobpulse.contract import DB_PATH, ROOT
from web.app import salary_reports

DIST = ROOT / "web" / "dist"
MARKER = DIST / "vercel.json"
# "outputDirectory": Vercel chỉ phục vụ file tĩnh trong public/. Thiếu nó, ai cũng tải được /data/jobpulse.db.
VERCEL = {"outputDirectory": "public",
          "rewrites": [{"source": "/(.*)", "destination": "/api/index"}],
          "functions": {"api/index.py": {"includeFiles": "{data,jobpulse,viz,web}/**"}}}
ENTRY = '''import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from web.app import create_app  # noqa: E402

app = create_app(read_only=True)
'''


def slim_database(target):
    """Chép database, bỏ phần web không cần. Mô tả thành chuỗi rỗng để skills_trend vẫn biết tin nào có mô tả."""
    source, con = sqlite3.connect(DB_PATH), sqlite3.connect(target)
    source.backup(con)
    source.close()
    con.executescript("""
        UPDATE jobs SET description = '' WHERE description IS NOT NULL;
        UPDATE history_jobs SET job_id = NULL, title = NULL, level = NULL, company = NULL, city = NULL,
                                country = NULL, work_type = NULL;
        UPDATE vn_baseline_nov SET title = NULL, company = NULL, description = NULL, url = NULL;
        DELETE FROM postings_desc;
    """)
    con.commit()
    con.execute("VACUUM")
    con.close()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not DB_PATH.exists():
        sys.exit("Chưa có data/jobpulse.db. Chạy: python build_db.py")
    if not (ROOT / "viz" / "data.js").exists():
        sys.exit("Chưa có viz/data.js. Chạy: python viz/build_data.py")
    if DIST.exists():
        if not MARKER.exists():
            sys.exit(f"{DIST} không phải do script này tạo, không xoá")
        for child in DIST.iterdir():          # giữ .vercel/ (liên kết với project trên Vercel)
            if child.name not in (".vercel", ".gitignore", ".env.local"):
                shutil.rmtree(child) if child.is_dir() else child.unlink()

    (DIST / "data").mkdir(parents=True, exist_ok=True)
    (DIST / "api").mkdir()
    (DIST / "public").mkdir()
    (DIST / "public" / "robots.txt").write_text("User-agent: *\nDisallow: /admin\n", encoding="utf-8")
    MARKER.write_text(json.dumps(VERCEL, indent=2), encoding="utf-8")
    (DIST / "api" / "index.py").write_text(ENTRY, encoding="utf-8")
    (DIST / "requirements.txt").write_text("flask>=3.0\n", encoding="utf-8")
    ignore = shutil.ignore_patterns("__pycache__", "dist", "data", "build_deploy.py", "*.md", ".gitignore")
    shutil.copytree(ROOT / "web", DIST / "web", ignore=ignore)
    shutil.copytree(ROOT / "jobpulse", DIST / "jobpulse", ignore=shutil.ignore_patterns("__pycache__", "crawlers"))
    (DIST / "viz").mkdir()
    for name in ("index.html", "data.js"):
        shutil.copy2(ROOT / "viz" / name, DIST / "viz" / name)

    slim_database(DIST / "data" / "jobpulse.db")
    con = sqlite3.connect(DB_PATH)
    (DIST / "web" / "data").mkdir()
    (DIST / "web" / "data" / "salary.json").write_text(
        json.dumps(salary_reports(con), ensure_ascii=False), encoding="utf-8")
    con.close()
    size = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file()) / 1e6
    print(f"Đã đóng gói {DIST.relative_to(ROOT)}: {size:.0f} MB. Tiếp theo: cd web/dist && vercel --prod")


if __name__ == "__main__":
    main()
