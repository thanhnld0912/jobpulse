"""Web JobPulse (người D phụ trách).

    python -m web.app        # mở http://127.0.0.1:5001

Web chỉ gọi hàm của A (source_stats, viz/), B (crud) và C (trends, skills_trend, vn_compare, salary_model) rồi vẽ.
Bản trên Vercel do web/build_deploy.py đóng gói: chỉ đọc, không có pandas/scikit-learn, số liệu model tính sẵn.
"""
import json
import os
import re
import secrets
import sqlite3
import unicodedata
from pathlib import Path

from flask import (Flask, abort, flash, g, jsonify, redirect, render_template, request, send_from_directory, session,
                   url_for)

from jobpulse import crud
from jobpulse.contract import DB_PATH, RATES_DATE, REGIONS, ROOT
from jobpulse.normalize import OTHER_ROLE, ROLE_NAMES
from jobpulse.skills_trend import rising_skills, top_skills
from jobpulse.source_stats import VN_REGIONS
from jobpulse.trends import VN_SOURCES, rising_roles, role_timeseries
from jobpulse.vn_compare import compare_nov_dec
from web import queries

VIZ_DIR = ROOT / "viz"
SALARY_JSON = Path(__file__).resolve().parent / "data" / "salary.json"   # chỉ có trong bản đóng gói
VN = "vn"                       # giá trị của bộ lọc: mọi tin Việt Nam (VietnamWorks)
DAYS = (3, 7, 14, 28)
MIN_WEEK_JOBS = 30              # tuần ít tin hơn thì tỉ trọng quá nhiễu, không vẽ
SALARY_EXAMPLES = ("Junior Frontend Developer", "QA Engineer", "Data Analyst", "Senior Backend Engineer",
                   "Senior Data Engineer", "DevOps Engineer", "Staff Machine Learning Engineer")


def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


ROLE_BY_SLUG = {slugify(r): r for r in ROLE_NAMES if r != OTHER_ROLE}


# ---------- định dạng số ----------
def fmt_int(n):
    return "–" if n is None else f"{n:,.0f}".replace(",", ".")


def _comma(text):
    return text.replace(".", ",").replace("-", "−")


def fmt_pct(x, digits=1):
    return "–" if x is None else _comma(f"{x * 100:.{digits}f}%")


def fmt_change(x, unit="%"):
    """+3,2% hoặc +3,2 điểm (chênh lệch tỉ trọng)."""
    return "–" if x is None else _comma(f"{x * 100:+.1f}") + unit


def fmt_money(v, unit="VND/tháng"):
    if v is None:
        return "–"
    return _comma(f"{v / 1e6:.1f}").removesuffix(",0") + " tr" if unit == "VND/tháng" else f"${v:,.0f}"


def fmt_date(d):
    return f"{d[8:10]}/{d[5:7]}/{d[:4]}" if d else "–"


def safe_url(url):
    """Link lấy từ dữ liệu crawl: chỉ nhận http(s), không cho javascript: lọt vào href."""
    return url if url and re.match(r"https?://", url, re.I) else None


# ---------- bộ lọc ----------
def read_scope():
    """Đọc bộ lọc trên URL thành tham số cho hàm của C. Giá trị lạ thì về mặc định."""
    data = "history" if request.args.get("data") == "history" else "crawl"
    region = request.args.get("region", "")
    if region != VN and region not in REGIONS:
        region = ""
    if data == "history" and region == VN:
        region = ""   # dữ liệu lịch sử gần như không có tin Việt Nam
    vietnam = region == VN or region in VN_REGIONS
    default_days = 28 if data == "history" else 14 if vietnam else 7
    days = request.args.get("days", type=int)
    if days not in DAYS:
        days = default_days
    return {
        "data": data, "region": region, "days": days, "vietnam": vietnam,
        "min_jobs": 5 if vietnam else 20,
        "query": {"region": None if region in ("", VN) else region, "sources": VN_SOURCES if region == VN else None},
        "label": {"": "mọi khu vực", VN: "Việt Nam"}.get(region, region),
    }


def weekly(con, **kwargs):
    """role_timeseries theo tuần, bỏ các tuần quá ít tin."""
    ts = role_timeseries(con, freq="week", **kwargs)
    keep = [i for i, n in enumerate(ts["totals"]) if n >= MIN_WEEK_JOBS]
    pick = lambda values: [values[i] for i in keep]
    return {"periods": pick(ts["periods"]), "totals": pick(ts["totals"]),
            "roles": {r: {"jobs": pick(v["jobs"]), "share": pick(v["share"])} for r, v in ts["roles"].items()}}


# ---------- model lương ----------
def salary_reports(con):
    """Kết quả model lương của C: đọc file tính sẵn nếu là bản đóng gói, không thì chạy model (lần đầu ~5 giây)."""
    if SALARY_JSON.exists():
        return json.loads(SALARY_JSON.read_text(encoding="utf-8"))
    from jobpulse import salary_model as sm   # cần pandas, scikit-learn
    reports = {}
    for dataset in ("history", "vn"):
        try:
            reports[dataset] = sm.evaluate(con, dataset)
        except ValueError:   # quá ít tin có lương
            reports[dataset] = None
    examples = [{"title": t, **sm.predict(con, t)} for t in SALARY_EXAMPLES] if reports["history"] else []
    words = sm.top_words(con, n=8) if reports["history"] else {"up": [], "down": []}
    return {**reports, "examples": examples, "words": words}


def create_app(db_path=DB_PATH, read_only=None):
    app = Flask(__name__)
    if read_only is None:
        read_only = bool(os.environ.get("VERCEL") or os.environ.get("JOBPULSE_READONLY"))
    app.config.update(DB_PATH=Path(db_path), READ_ONLY=read_only, SESSION_COOKIE_SAMESITE="Lax",
                      SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32))
    app.jinja_env.filters.update(int=fmt_int, pct=fmt_pct, change=fmt_change, money=fmt_money, date=fmt_date,
                                 slug=slugify, safe_url=safe_url)

    def get_db():
        if "db" not in g:
            path = app.config["DB_PATH"]
            if not path.exists():
                abort(503, "Chưa có data/jobpulse.db. Chạy: python build_db.py")
            if app.config["READ_ONLY"]:
                g.db = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)
            else:
                g.db = crud.connect(path)
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        if (con := g.pop("db", None)) is not None:
            con.close()

    @app.context_processor
    def common():
        def csrf_token():
            return session.setdefault("csrf", secrets.token_hex(16))
        return {"regions": REGIONS, "day_options": DAYS, "read_only": app.config["READ_ONLY"],
                "csrf_token": csrf_token, "rates_date": RATES_DATE,
                "credits": crud.list_sources(get_db()) if app.config["DB_PATH"].exists() else []}

    @app.errorhandler(404)
    @app.errorhandler(503)
    def show_error(error):
        return render_template("error.html", error=error), error.code

    # ----- trang xem -----
    @app.get("/")
    def index():
        con, scope = get_db(), read_scope()
        table = "history_jobs" if scope["data"] == "history" else "jobs_unique"
        report = rising_roles(con, table, days=scope["days"], min_jobs=scope["min_jobs"], **scope["query"])
        # Trộn nhiều nguồn thì tỉ trọng theo tuần lệch vì mỗi nguồn giữ tin dài ngắn khác nhau,
        # nên chỉ vẽ đường khi dữ liệu đến từ một nguồn.
        single_source = scope["data"] == "history" or scope["vietnam"]
        series = weekly(con, table=table, **scope["query"]) if single_source else None
        return render_template("index.html", scope=scope, report=report, series=series, stats=queries.overview(con))

    @app.get("/api/nghe-dang-len")
    def api_rising_roles():
        scope = read_scope()
        table = "history_jobs" if scope["data"] == "history" else "jobs_unique"
        return jsonify(rising_roles(get_db(), table, days=scope["days"], min_jobs=scope["min_jobs"], **scope["query"]))

    @app.get("/nghe")
    def roles():
        return render_template("roles.html", roles=queries.role_counts(get_db()))

    @app.get("/nghe/<slug>")
    def role(slug):
        name = ROLE_BY_SLUG.get(slug) or abort(404)
        con = get_db()
        vn_only = request.args.get("region") == VN
        sources = VN_SOURCES if vn_only else None
        counts = next((r for r in queries.role_counts(con) if r["role"] == name), {"jobs": 0, "jobs_vn": 0})
        history = weekly(con, table="history_jobs")
        line = history["roles"].get(name)
        return render_template(
            "role.html", role=name, slug=slug, vn_only=vn_only, counts=counts,
            series={"periods": history["periods"], "totals": history["totals"], "roles": {name: line}} if line else None,
            skills=top_skills(con, role=name, sources=sources, limit=12),
            rising=rising_skills(con, days=14 if vn_only else 7, role=name, sources=sources,
                                 min_jobs=3 if vn_only else 10),
            regions_of_role=queries.role_regions(con, name), jobs=queries.recent_jobs(con, name, vn_only))

    @app.get("/ky-nang")
    def skills():
        con, scope = get_db(), read_scope()
        role_name = request.args.get("role", "")
        if role_name not in ROLE_BY_SLUG.values():
            role_name = ""
        query = {**scope["query"], "role": role_name or None}
        return render_template("skills.html", scope=scope, role_name=role_name, role_names=ROLE_BY_SLUG.values(),
                               top=top_skills(con, limit=20, **query),
                               rising=rising_skills(con, days=scope["days"], min_jobs=3 if scope["vietnam"] else 10,
                                                    **query))

    @app.get("/viet-nam")
    def vietnam():
        con = get_db()
        has_snapshot = con.execute("SELECT COUNT(*) FROM vn_baseline_nov").fetchone()[0] > 0
        method = "snapshot" if has_snapshot and request.args.get("method") == "snapshot" else "posted"
        return render_template("vietnam.html", r=compare_nov_dec(con, method=method), has_snapshot=has_snapshot)

    @app.get("/luong")
    def salary():
        con = get_db()
        title = request.args.get("title", "").strip()[:120]
        dataset = "vn" if request.args.get("dataset") == "vn" else "history"
        live = not SALARY_JSON.exists()
        prediction = None
        if title and live:
            from jobpulse import salary_model
            region = "Hà Nội" if dataset == "vn" else "Mỹ"
            try:
                prediction = salary_model.predict(con, title, region=region, dataset=dataset)
            except ValueError as error:
                flash(str(error), "error")
        return render_template("salary.html", s=salary_reports(con), live=live, title=title, dataset=dataset,
                               prediction=prediction)

    # ----- trang của A: giữ nguyên viz/index.html, nhúng vào khung web -----
    @app.get("/nguon-du-lieu")
    def data_sources():
        return render_template("sources.html")

    @app.get("/viz/")
    @app.get("/viz/<any('data.js'):filename>")
    def viz(filename="index.html"):
        return send_from_directory(VIZ_DIR, filename)

    # ----- Admin: gọi crud.py của B -----
    def check_write():
        if app.config["READ_ONLY"]:
            abort(403, "Bản này chỉ cho xem")
        sent, expected = request.form.get("csrf", ""), session.get("csrf", "")
        if not expected or not secrets.compare_digest(sent.encode(), expected.encode()):
            abort(400, "Phiên làm việc đã hết hạn, tải lại trang rồi thử lại")

    def source_fields():
        return {"label": request.form.get("label", ""), "url": request.form.get("url", ""),
                "default_region": request.form.get("default_region", ""),
                "active": request.form.get("active") == "1", "note": request.form.get("note", "")}

    @app.get("/admin")
    def admin():
        return render_template("admin.html", sources=crud.list_sources(get_db()))

    @app.post("/admin/them")
    def admin_create():
        check_write()
        name = request.form.get("name", "").strip()
        try:
            crud.create_source(get_db(), name, **source_fields())
        except crud.SourceError as error:
            flash(str(error), "error")
        else:
            flash(f"Đã thêm nguồn {name}", "ok")
        return redirect(url_for("admin"))

    @app.get("/admin/<name>")
    def admin_edit(name):
        source = crud.get_source(get_db(), name) or abort(404)
        return render_template("admin_edit.html", s=source)

    @app.post("/admin/<name>/sua")
    def admin_update(name):
        check_write()
        try:
            result = crud.update_source(get_db(), name, **source_fields())
        except crud.SourceError as error:
            flash(str(error), "error")
            return redirect(url_for("admin_edit", name=name) if crud.get_source(get_db(), name) else url_for("admin"))
        flash(f"Đã sửa nguồn {name}, {fmt_int(result['jobs_reclassified'])} tin đổi vùng", "ok")
        return redirect(url_for("admin"))

    @app.post("/admin/<name>/xoa")
    def admin_delete(name):
        check_write()
        try:
            deleted = crud.delete_source(get_db(), name, delete_jobs=request.form.get("delete_jobs") == "1")
        except crud.SourceError as error:
            flash(str(error), "error")
            return redirect(url_for("admin_edit", name=name) if crud.get_source(get_db(), name) else url_for("admin"))
        flash(f"Đã xoá nguồn {name} và {fmt_int(deleted)} tin", "ok")
        return redirect(url_for("admin"))

    return app


if __name__ == "__main__":
    application = create_app()
    if DB_PATH.exists() and not SALARY_JSON.exists():
        print("Đang train model lương (~5 giây)...")
        connection = sqlite3.connect(DB_PATH)
        salary_reports(connection)
        connection.close()
    application.run(port=int(os.environ.get("PORT", 5001)))
