"""So sánh tin IT Việt Nam tháng 11 với tháng 12 (người C phụ trách).

Có 2 cách so, chọn bằng tham số `method`:

1. "snapshot" (mặc định khi có bảng vn_baseline_nov): ảnh chụp tháng 11 (vn_baseline_nov, crawl 19-20/11
   bởi nhóm khác) so với ảnh chụp tháng 12 (tin VietnamWorks còn mở trong lần crawl gần nhất của nhóm).
   Mốc tháng 11 chỉ tìm bằng 5 từ khóa dữ liệu/AI, nên chỉ so trong các nghề BASELINE_ROLES và mặc định chỉ lấy
   tin VietnamWorks của mốc tháng 11 để hai bên cùng một trang.
2. "posted": cùng nguồn VietnamWorks, tin đăng trong tháng 11 so với tin đăng trong tháng 12 (theo ngày đăng).
   Không cần dữ liệu ngoài, so được mọi nghề. VietnamWorks giữ tin khoảng 30 ngày nên tháng 11 chỉ còn
   các tin đăng từ khoảng 20/11 và chưa đóng; vì vậy so tỉ trọng, không so số tin tuyệt đối.

Hàm cho web (D gọi rồi vẽ):
    compare_nov_dec(con, method=None)   trả về dict: nov, dec (tổng quan mỗi tháng), roles, levels, regions,
                                        skills (mỗi dòng có nov/dec/change), salary, notes (ghi chú phải đưa vào báo cáo)

    python -m jobpulse.vn_compare
"""
import sqlite3
import sys
from collections import Counter
from statistics import median, quantiles

from jobpulse.contract import DB_PATH
from jobpulse.trends import OTHER_ROLE, VN_SOURCES

BASELINE_ROLES = ("Data", "AI/ML")   # các nghề mà 5 từ khóa của mốc tháng 11 nhắm tới
NOV, DEC = ("2026-11-01", "2026-12-01"), ("2026-12-01", "2027-01-01")


def _has_table(con, name):
    if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone():
        return False
    return con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] > 0


def _salary(low, high):
    if low and high:
        return (low + high) / 2
    return low or high


def _jobs_rows(con, where, params):
    """Tin trong bảng jobs, kèm danh sách kỹ năng."""
    rows = con.execute(f"""
        SELECT j.role, j.level, j.region, j.salary_min_vnd, j.salary_max_vnd, group_concat(s.name, '|')
        FROM jobs_unique j LEFT JOIN job_skills js ON js.job_id = j.id LEFT JOIN skills s ON s.id = js.skill_id
        WHERE {where} GROUP BY j.id""", params).fetchall()
    return [{"role": r, "level": lv, "region": rg, "salary": _salary(lo, hi), "skills": set(filter(None, (sk or "").split("|")))}
            for r, lv, rg, lo, hi, sk in rows]


def _baseline_rows(con, site):
    sql = "SELECT role, level, region, salary_min_vnd, salary_max_vnd, skills FROM vn_baseline_nov WHERE role != ?"
    params = [OTHER_ROLE]
    if site:
        sql += " AND LOWER(site) LIKE ?"
        params.append(f"%{site.lower()}%")
    return [{"role": r, "level": lv, "region": rg, "salary": _salary(lo, hi), "skills": set(filter(None, (sk or "").split(", ")))}
            for r, lv, rg, lo, hi, sk in con.execute(sql, params)]


def _summary(rows):
    salaries = sorted(r["salary"] for r in rows if r["salary"])
    q = quantiles(salaries, n=4) if len(salaries) >= 4 else [None, None, None]
    return {"jobs": len(rows), "with_salary": len(salaries),
            "salary_share": len(salaries) / len(rows) if rows else None,
            "salary_median": median(salaries) if salaries else None,
            "salary_p25": q[0], "salary_p75": q[2]}


def _compare(nov_rows, dec_rows, key, min_jobs=1):
    """Bảng so sánh theo một cột (role/level/region): số tin, tỉ trọng, lương trung vị mỗi tháng."""
    def stats(rows):
        out = {}
        for value, n in Counter(r[key] for r in rows).items():
            sal = [r["salary"] for r in rows if r[key] == value and r["salary"]]
            out[value] = (n, n / len(rows), median(sal) if len(sal) >= 3 else None)
        return out

    old, new = stats(nov_rows), stats(dec_rows)
    result = []
    for value in old.keys() | new.keys():
        (n0, s0, m0), (n1, s1, m1) = old.get(value, (0, 0.0, None)), new.get(value, (0, 0.0, None))
        if max(n0, n1) < min_jobs:
            continue
        result.append({key: value, "jobs_nov": n0, "jobs_dec": n1, "share_nov": s0, "share_dec": s1,
                       "share_change": s1 - s0, "salary_median_nov": m0, "salary_median_dec": m1,
                       "salary_growth": (m1 - m0) / m0 if m0 and m1 else None})
    result.sort(key=lambda r: r["share_change"], reverse=True)
    return result


def _skills(nov_rows, dec_rows, min_jobs=3):
    old = Counter(s for r in nov_rows for s in r["skills"])
    new = Counter(s for r in dec_rows for s in r["skills"])
    result = []
    for skill in old.keys() | new.keys():
        if max(old[skill], new[skill]) < min_jobs:
            continue
        s0, s1 = old[skill] / len(nov_rows), new[skill] / len(dec_rows)
        result.append({"skill": skill, "jobs_nov": old[skill], "jobs_dec": new[skill],
                       "share_nov": s0, "share_dec": s1, "share_change": s1 - s0})
    result.sort(key=lambda r: r["share_change"], reverse=True)
    return result


def compare_nov_dec(con, method=None, site="vietnamworks", min_jobs=3):
    """So tin IT Việt Nam tháng 11 với tháng 12. `method`: "snapshot", "posted" hoặc None (tự chọn).

    `site` chỉ dùng cho "snapshot": lọc mốc tháng 11 theo trang (None = mọi trang: TopCV, ITviec... nhưng khi đó
    hai bên không cùng nguồn). Lương tính theo VND/tháng.
    """
    if method is None:
        method = "snapshot" if _has_table(con, "vn_baseline_nov") else "posted"
    src = ",".join("?" * len(VN_SOURCES))
    notes = []

    if method == "snapshot":
        if not _has_table(con, "vn_baseline_nov"):
            raise ValueError("Chưa có bảng vn_baseline_nov: tải data/external/vietnam_jobs_2026-11.csv rồi chạy build_db.py")
        last = con.execute(f"SELECT MAX(last_seen) FROM jobs WHERE source IN ({src})", VN_SOURCES).fetchone()[0]
        roles = ",".join("?" * len(BASELINE_ROLES))
        nov = [r for r in _baseline_rows(con, site) if r["role"] in BASELINE_ROLES]
        dec = _jobs_rows(con, f"j.source IN ({src}) AND j.last_seen = ? AND j.role IN ({roles})",
                         [*VN_SOURCES, last, *BASELINE_ROLES])
        periods = {"nov": "crawl 19-20/11/2026", "dec": f"crawl {last}"}
        notes += [f"Chỉ so nghề {', '.join(BASELINE_ROLES)}: mốc tháng 11 chỉ tìm bằng 5 từ khóa dữ liệu/AI.",
                  "Mốc tháng 11 do nhóm khác crawl (repo LinhLaSieuSao/Data_Mining_Engineer), phải ghi nguồn.",
                  "Tháng 12 lấy cả tin thuộc ngành IT của VietnamWorks nên phạm vi rộng hơn 5 từ khóa một chút."]
        if site:
            notes.append(f"Mốc tháng 11 chỉ lấy tin của trang '{site}' để cùng nguồn với tháng 12.")
    elif method == "posted":
        base = f"j.source IN ({src}) AND j.role != ? AND j.posted_date >= ? AND j.posted_date < ?"
        nov = _jobs_rows(con, base, [*VN_SOURCES, OTHER_ROLE, *NOV])
        dec = _jobs_rows(con, base, [*VN_SOURCES, OTHER_ROLE, *DEC])
        first_nov = con.execute(f"SELECT MIN(posted_date) FROM jobs WHERE source IN ({src}) AND posted_date >= ?",
                                [*VN_SOURCES, NOV[0]]).fetchone()[0]
        last_dec = con.execute(f"SELECT MAX(posted_date) FROM jobs WHERE source IN ({src})", VN_SOURCES).fetchone()[0]
        periods = {"nov": f"đăng {first_nov} đến 30/11", "dec": f"đăng 01/12 đến {last_dec}"}
        notes += [("So theo ngày đăng trong cùng nguồn VietnamWorks. Tin tháng 11 chỉ còn tin chưa đóng (trang giữ "
                   "tin khoảng 30 ngày), nên so tỉ trọng, không so số tin tuyệt đối."),
                  "Bỏ tin không phải IT (nghề 'Khác')."]
    else:
        raise ValueError(f"method phải là 'snapshot' hoặc 'posted', không phải {method!r}")

    if not nov or not dec:
        notes.append("Một trong hai tháng không có tin, không so được.")
    return {
        "method": method, "periods": periods,
        "nov": _summary(nov), "dec": _summary(dec),
        "roles": _compare(nov, dec, "role", min_jobs) if nov and dec else [],
        "levels": _compare(nov, dec, "level", min_jobs) if nov and dec else [],
        "regions": _compare(nov, dec, "region", min_jobs) if nov and dec else [],
        "skills": _skills(nov, dec, min_jobs) if nov and dec else [],
        "notes": notes,
    }


def _money(v):
    return "" if v is None else f"{v / 1e6:.0f}tr"


def print_report(con, **kwargs):
    r = compare_nov_dec(con, **kwargs)
    print(f"\nTháng 11 ({r['periods']['nov']}) so với tháng 12 ({r['periods']['dec']}), cách '{r['method']}'")
    for month in ("nov", "dec"):
        s = r[month]
        print(f"  {month}: {s['jobs']} tin, {s['with_salary']} có lương, trung vị {_money(s['salary_median'])}"
              f" ({_money(s['salary_p25'])} - {_money(s['salary_p75'])})")
    for key, label in (("roles", "Nghề"), ("levels", "Cấp bậc"), ("regions", "Vùng")):
        print(f"\n{label:20}{'T11':>6}{'T12':>6}{'TT T11':>9}{'TT T12':>9}{'Chênh':>8}{'Lương T11':>11}{'T12':>7}")
        for row in r[key]:
            name = row["role" if key == "roles" else key[:-1]]
            print(f"{name:20}{row['jobs_nov']:>6}{row['jobs_dec']:>6}{row['share_nov']:>9.1%}{row['share_dec']:>9.1%}"
                  f"{row['share_change'] * 100:>+7.1f}đ{_money(row['salary_median_nov']):>11}{_money(row['salary_median_dec']):>7}")
    print("\nKỹ năng tăng:", ", ".join(f"{k['skill']} {k['share_change'] * 100:+.1f}đ" for k in r["skills"][:6]))
    print("Kỹ năng giảm:", ", ".join(f"{k['skill']} {k['share_change'] * 100:+.1f}đ" for k in r["skills"][-6:]))
    print("Ghi chú:\n  - " + "\n  - ".join(r["notes"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    connection = sqlite3.connect(DB_PATH)
    print_report(connection, method="posted")
    if _has_table(connection, "vn_baseline_nov"):
        print_report(connection, method="snapshot")
