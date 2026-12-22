"""Test sinh ngẫu nhiên (property-based) cho parse_salary: máy tự sinh hàng trăm chuỗi lương và kiểm tra các tính chất
luôn phải đúng, thay vì chỉ thử vài ví dụ viết tay như tests/test_normalize.py.

Cần thư viện Hypothesis (không có trong requirements.txt); máy không có thì các test này tự bỏ qua:
    uv run --no-project --with-requirements requirements.txt --with hypothesis python -m unittest -v tests.test_salary_properties
Mặc định mỗi test thử 300 chuỗi; muốn thử kỹ (5.000 chuỗi mỗi test, khoảng 1 phút) thì đặt HYPOTHESIS_PROFILE=deep.

Bốn loại tính chất:
- Giới hạn: không bao giờ báo lỗi; kết quả hoặc (None, None), hoặc nằm trong 1 triệu - MAX_SALARY_VND và min <= max.
- Bất biến: viết khác cách nhưng cùng ý thì cùng kết quả ("tr" / "triệu", có dấu phẩy nghìn hay không, chữ hoa/thường,
  thêm khoảng trắng, đảo thứ tự hai đầu khoảng lương).
- Đối chiếu: so với một cách tính đơn giản viết riêng cho dạng chuẩn "4000 - 6000 SGD/monthly".
- Tỉ lệ: lương năm = 12 x lương tháng; tỉ giá gấp đôi thì lương VND gấp đôi.
"""
import os
import unittest

from jobpulse.normalize import MAX_SALARY_VND, parse_salary

try:
    from hypothesis import assume, given, settings, strategies as st
except ImportError:   # chưa cài Hypothesis: bỏ qua cả file
    raise unittest.SkipTest("Chưa cài hypothesis") from None

settings.register_profile("default", max_examples=300)
settings.register_profile("deep", max_examples=5_000, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "default"))

RATES = {"VND": 1, "USD": 26_000, "EUR": 28_000, "GBP": 33_000, "SGD": 20_000, "SEK": 2_500}
FOREIGN = sorted(set(RATES) - {"VND"})

million = st.integers(min_value=2, max_value=900)              # triệu VND/tháng
monthly_foreign = st.integers(min_value=200, max_value=40_000)   # đơn vị tiền nước ngoài/tháng
annual_foreign = st.integers(min_value=15_000, max_value=480_000)


def within_bounds(result):
    low, high = result
    if low is None and high is None:
        return True
    values = [v for v in result if v is not None]
    return (all(isinstance(v, int) and 1_000_000 <= v <= MAX_SALARY_VND for v in values)
            and (low is None or high is None or low <= high))


class BoundsTest(unittest.TestCase):
    @given(st.text())
    def test_any_text_never_crashes_and_stays_in_bounds(self, text):
        self.assertTrue(within_bounds(parse_salary(text, RATES)))

    @given(st.lists(st.sampled_from(["$", "€", "S$", "tr", "triệu", "k", "K", "-", "–", " ", "/", "tháng", "month",
                                     "year", "hour", "+", "equity", "SGD", "USD", "upto", "Từ", "Tới", ",", ".",
                                     "0", "1", "5", "12", "250", "3000", "80000"]), max_size=12).map("".join))
    def test_salary_like_noise_stays_in_bounds(self, text):
        # Ghép ngẫu nhiên các mảnh hay gặp trong chuỗi lương: dễ chạm các nhánh khó hơn text ngẫu nhiên
        self.assertTrue(within_bounds(parse_salary(text, RATES)))

    @given(million, million)
    def test_range_is_ordered(self, a, b):
        low, high = parse_salary(f"{a}tr-{b}tr ₫/tháng", RATES)
        self.assertLessEqual(low, high)


class InvarianceTest(unittest.TestCase):
    @given(million, million)
    def test_tr_and_trieu_and_full_digits_agree(self, a, b):
        expected = parse_salary(f"{a}tr-{b}tr ₫/tháng", RATES)
        self.assertEqual(parse_salary(f"{a} triệu - {b} triệu", RATES), expected)
        self.assertEqual(parse_salary(f"{a}.000.000 - {b}.000.000 VND", RATES), expected)

    @given(monthly_foreign, monthly_foreign)
    def test_thousands_separator_does_not_matter(self, a, b):
        self.assertEqual(parse_salary(f"$ {a:,}-{b:,} /tháng", RATES), parse_salary(f"$ {a}-{b} /tháng", RATES))

    @given(monthly_foreign, monthly_foreign, st.sampled_from(FOREIGN))
    def test_case_spacing_and_order_do_not_matter(self, a, b, currency):
        expected = parse_salary(f"{a} - {b} {currency}/monthly", RATES)
        self.assertEqual(parse_salary(f"{a}-{b} {currency.lower()}/MONTHLY", RATES), expected)
        self.assertEqual(parse_salary(f"  {a}   -   {b}  {currency} / monthly ", RATES), expected)
        self.assertEqual(parse_salary(f"{b} - {a} {currency}/monthly", RATES), expected)

    @given(annual_foreign)
    def test_equity_and_401k_are_ignored(self, a):
        base = parse_salary(f"${a:,}/year", RATES)
        self.assertEqual(parse_salary(f"${a:,}/year + equity", RATES), base)
        self.assertEqual(parse_salary(f"${a:,}/year + 401k", RATES), base)


class DifferentialTest(unittest.TestCase):
    @given(monthly_foreign, monthly_foreign, st.sampled_from(FOREIGN))
    def test_canonical_monthly_matches_simple_formula(self, a, b, currency):
        low, high = sorted((a, b))
        expected = (round(low * RATES[currency]), round(high * RATES[currency]))
        assume(all(1_000_000 <= v <= MAX_SALARY_VND for v in expected))
        self.assertEqual(parse_salary(f"{a} - {b} {currency}/monthly", RATES), expected)

    @given(million)
    def test_upto_and_from_keep_one_side(self, a):
        self.assertEqual(parse_salary(f"Tới {a}tr ₫/tháng", RATES), (None, a * 1_000_000))
        self.assertEqual(parse_salary(f"Từ {a}tr ₫/tháng", RATES), (a * 1_000_000, None))


class ScalingTest(unittest.TestCase):
    @given(st.integers(min_value=100, max_value=5_000).map(lambda x: x * 12), st.sampled_from(FOREIGN))
    def test_annual_is_twelve_times_monthly(self, annual, currency):
        yearly = parse_salary(f"{annual} {currency}/annual", RATES)
        monthly = parse_salary(f"{annual // 12} {currency}/monthly", RATES)
        self.assertEqual(yearly, monthly)

    @given(monthly_foreign, st.integers(min_value=1_000, max_value=15_000))
    def test_double_rate_doubles_vnd(self, amount, rate):
        single = parse_salary(f"{amount} USD/monthly", {"USD": rate})
        double = parse_salary(f"{amount} USD/monthly", {"USD": 2 * rate})
        assume(single != (None, None) and double != (None, None))
        self.assertEqual(double[0], 2 * single[0])


if __name__ == "__main__":
    unittest.main()
