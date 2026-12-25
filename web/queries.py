"""Truy vấn hiển thị của web (người D): danh sách, đếm đơn giản, không phân tích.

Phân tích (nghề đang lên, kỹ năng, lương...) luôn gọi hàm của C; nguồn dữ liệu gọi hàm của A và B.
"""
from jobpulse.normalize import OTHER_ROLE


def overview(con):
    """Các con số ở đầu trang chủ."""
    jobs, it_jobs, salary, sources, first, last = con.execute("""
        SELECT COUNT(*), SUM(role != ?), SUM(role != ? AND COALESCE(salary_min_vnd, salary_max_vnd) IS NOT NULL),
               COUNT(DISTINCT source), MIN(first_seen), MAX(last_seen) FROM jobs_unique""",
        (OTHER_ROLE, OTHER_ROLE)).fetchone()
    history = con.execute("SELECT COUNT(*) FROM history_jobs").fetchone()[0]
    return {"jobs": jobs, "it_jobs": it_jobs or 0, "with_salary": salary or 0, "sources": sources,
            "first_crawl": first, "last_crawl": last, "history": history}


def role_counts(con):
    """Số tin không trùng và số tin ở Việt Nam của mỗi nghề, nhiều nhất trước."""
    return [{"role": r, "jobs": n, "jobs_vn": vn} for r, n, vn in con.execute("""
        SELECT role, COUNT(*), SUM(source = 'vietnamworks') FROM jobs_unique
        WHERE role != ? GROUP BY role ORDER BY COUNT(*) DESC""", (OTHER_ROLE,))]


def role_regions(con, role):
    return [{"name": r, "jobs": n} for r, n in con.execute(
        "SELECT region, COUNT(*) FROM jobs_unique WHERE role = ? GROUP BY region ORDER BY COUNT(*) DESC", (role,))]


def recent_jobs(con, role, vn_only=False, limit=20):
    """Tin mới nhất của một nghề, kèm link về tin gốc (giấy phép của các nguồn yêu cầu)."""
    extra = " AND j.source = 'vietnamworks'" if vn_only else ""
    return [dict(zip(("title", "company", "region", "level", "salary_raw", "posted_date", "url", "source"), row))
            for row in con.execute(f"""
                SELECT j.title, j.company, j.region, j.level, j.salary_raw, j.posted_date, j.url, s.label
                FROM jobs_unique j JOIN sources s ON s.name = j.source
                WHERE j.role = ? AND j.posted_date IS NOT NULL{extra}
                ORDER BY j.posted_date DESC, j.id DESC LIMIT ?""", (role, limit))]
