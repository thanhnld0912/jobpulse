"""Model đoán lương từ tiêu đề, nghề, cấp bậc, vùng (người C phụ trách).

Model: hồi quy Ridge trên log(lương). Đầu vào gồm
- tiêu đề tin, tách thành từ và cặp từ (TF-IDF), ví dụ "senior", "staff engineer", "intern";
- nghề, cấp bậc, vùng, hình thức làm việc, nước (mã hóa one-hot);
- kỹ năng (nếu bộ dữ liệu có).
Log(lương) vì lương lệch phải: sai 10 triệu với người lương 20 triệu khác hẳn với người lương 200 triệu.

So với mốc đơn giản: đoán bằng lương trung vị của nghề. Model phải có MAE thấp hơn mốc thì mới có ý nghĩa.

Bộ dữ liệu (`dataset`):
- "history": history_jobs, ~55.600 tin có lương, chủ yếu Mỹ, USD/năm. Bộ chính để báo cáo MAE.
- "vn": tin Việt Nam có lương (VietnamWorks + mốc tháng 11 nếu có), VND/tháng. Ít tin nên đánh giá bằng 5-fold.
- "desc": postings_desc (dữ liệu ngoài, có kỹ năng từ mô tả đầy đủ), VND/tháng.

Hàm cho web (D gọi rồi vẽ/hiển thị):
    evaluate(con, dataset="history")    MAE của model và của mốc, MAE theo nghề
    predict(con, "Senior Data Engineer", region="Mỹ")    lương dự đoán
    top_words(con, dataset="history")   từ trong tiêu đề làm lương tăng/giảm nhiều nhất

    python -m jobpulse.salary_model
"""
import sqlite3
import sys

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import KFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from jobpulse.contract import DB_PATH
from jobpulse.normalize import classify_level, classify_role

OTHER_ROLE = "Khác"
CATEGORIES = ["role", "level", "region", "work_type", "country"]
UNITS = {"history": "USD/năm", "vn": "VND/tháng", "desc": "VND/tháng"}
SEED = 42
VN_RANGE_DATASETS = ("vn",)
VN_SALARY_RANGE = (3_000_000, 200_000_000)   # VND/tháng

_MODELS = {}   # dataset -> model đã train trên toàn bộ dữ liệu (train 1 lần mỗi lần chạy)
_REPORTS = {}  # dataset -> kết quả evaluate()


def _has_table(con, name):
    return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def load_dataset(con, dataset="history"):
    """DataFrame có cột title, role, level, region, work_type, country, skills, salary (đơn vị theo UNITS).
    Bộ "history" có thêm cột posted_date."""
    if dataset == "history":
        sql = """SELECT title, role, level, region, work_type, country, '' AS skills, posted_date,
                        COALESCE((salary_min_usd_year + salary_max_usd_year) / 2.0,
                                 salary_min_usd_year, salary_max_usd_year) AS salary
                 FROM history_jobs WHERE salary_min_usd_year IS NOT NULL OR salary_max_usd_year IS NOT NULL"""
        df = pd.read_sql_query(sql, con)
    elif dataset == "vn":
        sql = """SELECT j.title, j.role, j.level, j.region, j.work_type, 'VN' AS country,
                        COALESCE(group_concat(s.name, ' '), '') AS skills,
                        COALESCE((j.salary_min_vnd + j.salary_max_vnd) / 2.0, j.salary_min_vnd, j.salary_max_vnd) AS salary
                 FROM jobs_unique j LEFT JOIN job_skills js ON js.job_id = j.id LEFT JOIN skills s ON s.id = js.skill_id
                 WHERE j.source = 'vietnamworks' AND (j.salary_min_vnd IS NOT NULL OR j.salary_max_vnd IS NOT NULL)
                 GROUP BY j.id"""
        df = pd.read_sql_query(sql, con)
        if _has_table(con, "vn_baseline_nov"):
            nov = pd.read_sql_query(
                """SELECT title, role, level, region, work_type, 'VN' AS country, REPLACE(skills, ', ', ' ') AS skills,
                          COALESCE((salary_min_vnd + salary_max_vnd) / 2.0, salary_min_vnd, salary_max_vnd) AS salary
                   FROM vn_baseline_nov WHERE salary_min_vnd IS NOT NULL OR salary_max_vnd IS NOT NULL""", con)
            df = pd.concat([df, nov], ignore_index=True)
    elif dataset == "desc":
        if not _has_table(con, "postings_desc") or not con.execute("SELECT COUNT(*) FROM postings_desc").fetchone()[0]:
            raise ValueError("Chưa có bảng postings_desc: tải file vào data/external rồi chạy build_db.py")
        df = pd.read_sql_query(
            """SELECT title, role, level, region, work_type, country, REPLACE(skills, ', ', ' ') AS skills,
                      COALESCE((salary_min_vnd + salary_max_vnd) / 2.0, salary_min_vnd, salary_max_vnd) AS salary
               FROM postings_desc WHERE salary_min_vnd IS NOT NULL OR salary_max_vnd IS NOT NULL""", con)
    else:
        raise ValueError(f"dataset phải là một trong {list(UNITS)}")

    df["salary"] = pd.to_numeric(df["salary"], errors="coerce")
    df = df[df["role"] != OTHER_ROLE].dropna(subset=["salary", "title"])
    df = df[df["salary"] > 0]
    if dataset in VN_RANGE_DATASETS:
        # Bỏ lương ngoài khoảng hợp lý ở Việt Nam: thường là lỗi đọc lương (vd "100 - 110 USD" của thực tập sinh
        # bị hiểu là lương theo giờ thành ~460 triệu/tháng) hoặc phụ cấp thực tập vài trăm nghìn.
        df = df[df["salary"].between(*VN_SALARY_RANGE)]
    df = df.reset_index(drop=True)
    for col in CATEGORIES:
        df[col] = df[col].fillna("?").astype(str)
    df["skills"] = df["skills"].fillna("")
    return df


def build_pipeline(alpha=1.0, use_skills=False):
    features = [
        ("title", TfidfVectorizer(ngram_range=(1, 2), min_df=3, sublinear_tf=True), "title"),
        ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORIES),
    ]
    if use_skills:
        # Tên kỹ năng có thể có dấu chấm, cộng, thăng (".NET", "C++", "C#"): tách theo khoảng trắng
        features.append(("skills", TfidfVectorizer(token_pattern=r"\S+", lowercase=False, binary=True), "skills"))
    return Pipeline([("features", ColumnTransformer(features)), ("ridge", Ridge(alpha=alpha))])


def _fit(df, alpha, use_skills):
    model = build_pipeline(alpha, use_skills)
    model.fit(df, np.log(df["salary"]))
    return model


def _role_baseline(train, test):
    """Mốc: đoán bằng lương trung vị của nghề (trong tập train)."""
    medians = train.groupby("role")["salary"].median()
    return test["role"].map(medians).fillna(train["salary"].median())


def _metrics(y, pred, base, roles):
    by_role = []
    for role in sorted(set(roles)):
        mask = (roles == role).to_numpy()
        by_role.append({"role": role, "jobs": int(mask.sum()),
                        "mae": float(mean_absolute_error(y[mask], pred[mask])),
                        "mae_baseline": float(mean_absolute_error(y[mask], base[mask])),
                        "salary_median": float(np.median(y[mask]))})
    return {
        "mae": float(mean_absolute_error(y, pred)),
        "mae_baseline": float(mean_absolute_error(y, base)),
        "mape": float(np.mean(np.abs(pred - y) / y)),          # sai trung bình bao nhiêu % so với lương thật
        "within_20pct": float(np.mean(np.abs(pred - y) / y <= 0.2)),
        "r2": float(r2_score(y, pred)),
        "salary_median": float(np.median(y)),
        "by_role": sorted(by_role, key=lambda r: -r["jobs"]),
    }


def evaluate(con, dataset="history", alpha=None, refresh=False):
    """Đánh giá model. Trả về dict: dataset, unit, method, jobs, mae, mae_baseline, mape, within_20pct, r2,
    salary_median, alpha, by_role (MAE theo nghề), time_split (chỉ "history": train trước 01/10, test từ 01/10).

    - "history": chia ngẫu nhiên 80% train, 20% test.
    - "vn", "desc": ít tin nên dùng 5-fold cross-validation (mỗi tin được đoán bởi model không thấy nó).
    `alpha` = độ mạnh điều chuẩn của Ridge; bỏ trống = tự chọn trong (0.3, 1, 3) theo MAE trên tập kiểm định.
    """
    key = (dataset, alpha)
    if key in _REPORTS and not refresh:
        return _REPORTS[key]
    df = load_dataset(con, dataset)
    use_skills = dataset != "history"
    if len(df) < 30:
        raise ValueError(f"Bộ {dataset} chỉ có {len(df)} tin có lương, quá ít để train")

    if alpha is None:   # chọn alpha trên một phần của dữ liệu train, không nhìn tập test
        tune_train, tune_val = train_test_split(df, test_size=0.2, random_state=SEED + 1)
        scores = {}
        for a in (0.3, 1.0, 3.0):
            pred = np.exp(_fit(tune_train, a, use_skills).predict(tune_val))
            scores[a] = mean_absolute_error(tune_val["salary"], pred)
        alpha = min(scores, key=scores.get)

    if dataset == "history":
        train, test = train_test_split(df, test_size=0.2, random_state=SEED)
        pred = np.exp(_fit(train, alpha, use_skills).predict(test))
        report = {"method": "80/20 ngẫu nhiên", "jobs_train": len(train), "jobs_test": len(test),
                  **_metrics(test["salary"].to_numpy(), pred, _role_baseline(train, test).to_numpy(), test["role"])}
        # Kiểm tra thêm: train trên tin cũ, đoán tin mới (giống cách dùng thật)
        posted = df["posted_date"].fillna("")
        old, new = df[posted < "2026-10-01"], df[posted >= "2026-10-01"]
        if len(old) >= 100 and len(new) >= 100:
            p = np.exp(_fit(old, alpha, use_skills).predict(new))
            report["time_split"] = {"train_until": "2026-09-30", "jobs_train": len(old), "jobs_test": len(new),
                                    "mae": float(mean_absolute_error(new["salary"], p)),
                                    "mae_baseline": float(mean_absolute_error(new["salary"], _role_baseline(old, new)))}
    else:
        folds = KFold(5, shuffle=True, random_state=SEED)
        pred = np.exp(cross_val_predict(build_pipeline(alpha, use_skills), df, np.log(df["salary"]), cv=folds))
        base = np.empty(len(df))
        for tr, te in folds.split(df):
            base[te] = _role_baseline(df.iloc[tr], df.iloc[te]).to_numpy()
        report = {"method": "5-fold cross-validation", "jobs_train": len(df), "jobs_test": len(df),
                  **_metrics(df["salary"].to_numpy(), pred, base, df["role"])}

    report = {"dataset": dataset, "unit": UNITS[dataset], "jobs": len(df), "alpha": alpha, **report}
    _REPORTS[key] = report
    return report


def get_model(con, dataset="history"):
    """Model train trên toàn bộ dữ liệu của bộ `dataset` (alpha lấy từ evaluate)."""
    if dataset not in _MODELS:
        alpha = evaluate(con, dataset)["alpha"]
        _MODELS[dataset] = _fit(load_dataset(con, dataset), alpha, dataset != "history")
    return _MODELS[dataset]


def predict(con, title, role=None, level=None, region="Mỹ", work_type=None, country=None, skills=(),
            dataset="history"):
    """Đoán lương cho một tin. role/level bỏ trống thì đoán từ tiêu đề như build_db.

    Trả về {"salary", "low", "high", "unit", "role", "level"}; low/high = salary ± MAPE của model
    (khoảng sai thường gặp, không phải khoảng tin cậy thống kê).
    """
    role = role or classify_role(title)
    level = level or classify_level(title)
    if country is None:
        country = {"Mỹ": "US"}.get(region, "VN" if dataset == "vn" else "?")
    row = pd.DataFrame([{"title": title, "role": role, "level": level, "region": region or "?",
                         "work_type": work_type or "?", "country": country, "skills": " ".join(skills)}])
    salary = float(np.exp(get_model(con, dataset).predict(row)[0]))
    mape = evaluate(con, dataset)["mape"]
    return {"salary": salary, "low": salary * (1 - mape), "high": salary * (1 + mape),
            "unit": UNITS[dataset], "role": role, "level": level}


def top_words(con, dataset="history", n=15, min_jobs=50, single_words=True):
    """Từ/cặp từ trong tiêu đề làm lương dự đoán tăng hoặc giảm nhiều nhất (giữ các yếu tố khác như nhau).

    Chỉ xét từ xuất hiện trong ít nhất `min_jobs` tin, để không lấy từ hiếm (tên công ty, tên dự án).
    `single_words=True` chỉ lấy từ đơn: hệ số của cặp từ thường chỉ bù cho từ đơn ("principal" +, "principal sr" -)
    nên khó giải thích trong báo cáo.
    Trả về {"up": [{"word", "effect", "jobs"}], "down": [...]}, effect = 0.12 nghĩa là lương cao hơn khoảng 12%.
    """
    model = get_model(con, dataset)
    vectorizer = model.named_steps["features"].named_transformers_["title"]
    counts = np.asarray((vectorizer.transform(load_dataset(con, dataset)["title"]) > 0).sum(axis=0)).ravel()
    names = model.named_steps["features"].get_feature_names_out()
    coef = model.named_steps["ridge"].coef_
    title_cols = [i for i, name in enumerate(names) if name.startswith("title__")]
    words = sorted(((names[i].split("__", 1)[1], coef[i], int(counts[k])) for k, i in enumerate(title_cols)
                    if counts[k] >= min_jobs and not (single_words and " " in names[i])), key=lambda w: w[1])
    as_dict = lambda items: [{"word": w, "effect": float(np.exp(c) - 1), "jobs": m} for w, c, m in items]
    return {"up": as_dict(reversed(words[-n:])), "down": as_dict(words[:n])}


def _fmt(value, unit):
    return f"{value / 1e6:.1f}tr" if unit == "VND/tháng" else f"${value:,.0f}"


def print_report(con, dataset):
    r = evaluate(con, dataset)
    u = r["unit"]
    print(f"\nModel lương, bộ '{dataset}' ({r['jobs']:,} tin, {u}), {r['method']}, alpha={r['alpha']}")
    print(f"  MAE model: {_fmt(r['mae'], u)}   MAE mốc (trung vị theo nghề): {_fmt(r['mae_baseline'], u)}   "
          f"giảm {1 - r['mae'] / r['mae_baseline']:.0%}")
    print(f"  Sai trung bình {r['mape']:.0%} lương thật, {r['within_20pct']:.0%} tin đoán sai không quá 20%, "
          f"R² = {r['r2']:.2f}, lương trung vị {_fmt(r['salary_median'], u)}")
    if "time_split" in r:
        t = r["time_split"]
        print(f"  Train đến 30/09, test từ 01/10 ({t['jobs_test']:,} tin): MAE {_fmt(t['mae'], u)}, "
              f"mốc {_fmt(t['mae_baseline'], u)}")
    print(f"  {'Nghề':20}{'Tin':>7}{'MAE':>11}{'MAE mốc':>11}")
    for row in r["by_role"]:
        print(f"  {row['role']:20}{row['jobs']:>7,}{_fmt(row['mae'], u):>11}{_fmt(row['mae_baseline'], u):>11}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    connection = sqlite3.connect(DB_PATH)
    print_report(connection, "history")
    words = top_words(connection)
    print("\n  Từ làm lương cao:", ", ".join(f"{w['word']} {w['effect']:+.0%}" for w in words["up"][:10]))
    print("  Từ làm lương thấp:", ", ".join(f"{w['word']} {w['effect']:+.0%}" for w in words["down"][:10]))
    for title in ("Senior Data Engineer", "Junior Frontend Developer", "Staff Machine Learning Engineer"):
        p = predict(connection, title)
        print(f"  {title}: {_fmt(p['salary'], p['unit'])} ({_fmt(p['low'], p['unit'])} - {_fmt(p['high'], p['unit'])})")
    print_report(connection, "vn")
    if _has_table(connection, "postings_desc") and connection.execute("SELECT COUNT(*) FROM postings_desc").fetchone()[0]:
        print_report(connection, "desc")
