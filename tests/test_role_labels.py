"""Đo độ chính xác của classify_role trên mẫu gắn nhãn tay (tests/data/role_labels.csv).

    python -m tests.test_role_labels     # in bảng precision/recall từng nhóm và các tin xếp sai
    python -m unittest                   # chạy cùng các test khác, báo lỗi nếu độ chính xác tụt

Mẫu: 235 tiêu đề lấy ngẫu nhiên ngày 22/12/2026 (seed 20261222), 80 tin VietnamWorks, phần còn lại chia cho 8 nguồn
nước ngoài. Nhãn gắn chỉ dựa vào tiêu đề, theo quy ước:
- Theo chức năng công việc, không theo lĩnh vực: "Business Analyst (BA AI)" là BA/Product, không phải AI/ML.
- Tiêu đề gộp nhiều vai trò ngang nhau ("Software - AI - Cloud") thì lấy theo thứ tự ưu tiên của ROLES trong normalize.py.
- Không đủ thông tin ("Staff Engineer", "Associate"), bán hàng/chăm sóc khách hàng cho công ty công nghệ, designer,
  project manager không có dấu hiệu IT: "Khác".
- Theo quy ước sẵn có của nhóm: .NET, PHP, backend là Web/Full-stack; SAP/ERP là Software; hạ tầng IT là DevOps/Cloud;
  viễn thông là IT Support/Network.
Sửa quy tắc trong normalize.py xong thì chạy lại file này để xem tin nào đổi đúng/sai.
"""
import csv
import sys
import unittest
from collections import Counter
from pathlib import Path

from jobpulse.normalize import OTHER_ROLE, ROLES, classify_role

LABELS_FILE = Path(__file__).parent / "data" / "role_labels.csv"
# Đo ngày 22/12/2026: 73,6% với quy tắc trên main, 85,5% sau khi thêm quy tắc tiếng Việt (chưa nhìn mẫu này),
# 92,3% sau khi sửa thêm dựa trên lỗi thấy trong mẫu (con số này lạc quan, báo cáo nên dùng 85,5%).
# Sửa quy tắc làm tụt dưới mức này thì test báo lỗi.
MIN_ACCURACY = 0.90


def load_labels():
    with open(LABELS_FILE, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def evaluate(classify=classify_role, rows=None):
    """Trả về dict: accuracy, it_precision, it_recall, per_class {nhóm: (precision, recall, số tin)}, errors."""
    rows = load_labels() if rows is None else rows
    pairs = [(r["label"], classify(r["title"]), r) for r in rows]
    tp, predicted, actual = Counter(), Counter(), Counter()
    for gold, pred, _ in pairs:
        actual[gold] += 1
        predicted[pred] += 1
        tp[gold] += gold == pred
    per_class = {}
    for name in [n for n, _ in ROLES] + [OTHER_ROLE]:
        if actual[name] or predicted[name]:
            per_class[name] = (tp[name] / predicted[name] if predicted[name] else None,
                               tp[name] / actual[name] if actual[name] else None, actual[name])
    # Câu hỏi "có phải việc IT không": nhãn IT nào cũng tính, không cần đúng nhóm
    it_pred = [p != OTHER_ROLE for _, p, _ in pairs]
    it_gold = [g != OTHER_ROLE for g, _, _ in pairs]
    both = sum(p and g for p, g in zip(it_pred, it_gold))
    return {
        "n": len(pairs),
        "accuracy": sum(tp.values()) / len(pairs),
        "it_precision": both / sum(it_pred),
        "it_recall": both / sum(it_gold),
        "per_class": per_class,
        "errors": [(r["source"], g, p, r["title"]) for g, p, r in pairs if g != p],
    }


def print_report(result, title="classify_role"):
    print(f"{title}: {result['n']} tin, đúng nhóm {result['accuracy']:.1%}, "
          f"nhận ra việc IT: precision {result['it_precision']:.1%}, recall {result['it_recall']:.1%}")
    print(f"  {'Nhóm':20} {'Precision':>9} {'Recall':>7} {'Số tin':>6}")
    fmt = lambda v: "   -" if v is None else f"{v:.0%}"
    for name, (p, r, n) in result["per_class"].items():
        print(f"  {name:20} {fmt(p):>9} {fmt(r):>7} {n:>6}")


class RoleLabelsTest(unittest.TestCase):
    def test_labels_use_known_roles(self):
        known = {n for n, _ in ROLES} | {OTHER_ROLE}
        self.assertEqual({r["label"] for r in load_labels()} - known, set())

    def test_accuracy_does_not_drop(self):
        result = evaluate()
        self.assertGreaterEqual(result["accuracy"], MIN_ACCURACY,
                                "Độ chính xác tụt, chạy python -m tests.test_role_labels để xem tin nào sai")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    result = evaluate()
    print_report(result)
    print("\nXếp sai (nguồn | nhãn đúng -> máy xếp | tiêu đề):")
    for source, gold, pred, title in sorted(result["errors"], key=lambda e: (e[1], e[2])):
        print(f"  {source[:12]:12} | {gold} -> {pred} | {title[:80]}")
