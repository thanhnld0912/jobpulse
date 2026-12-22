"""Test chuẩn hoá: nhóm nghề cho tin tiếng Việt, lương kiểu nước ngoài. Chạy: python -m unittest -v"""
import doctest
import unittest

from jobpulse import normalize
from jobpulse.normalize import (
    classify_level, classify_region, classify_role, dedup_key, detect_currency, find_duplicates, parse_salary,
    region_from_country,
)

# Tỉ giá cố định cho test, để test không đổi kết quả khi contract.py cập nhật tỉ giá
RATES = {"VND": 1, "USD": 26_000, "EUR": 30_000, "GBP": 35_000, "SGD": 20_000, "SEK": 2_500, "CAD": 19_000}


def load_tests(loader, tests, ignore):
    tests.addTests(doctest.DocTestSuite(normalize))   # chạy luôn các ví dụ trong docstring
    return tests


class RoleTest(unittest.TestCase):
    def check(self, cases):
        for title, role in cases:
            with self.subTest(title=title):
                self.assertEqual(classify_role(title), role)

    def test_vietnamese_titles(self):
        self.check([
            ("Chuyên Viên An Ninh Thông Tin", "Security"),
            ("Kỹ Sư An Ninh Thông Tin", "Security"),
            ("Chuyên viên cao cấp Bảo mật dữ liệu - Khối Dữ liệu", "Security"),
            ("Kỹ Sư Hệ Thống Mạng (Thu Nhập: Từ 250 Triệu 400 Triệu/Năm)", "IT Support/Network"),
            ("Kỹ Sư Network", "IT Support/Network"),
            ("Kỹ Sư Hệ Thống Máy Chủ & Trung Tâm Dữ Liệu", "IT Support/Network"),
            ("[Hà Nội] Chuyên Viên Hệ Thống Thông Tin Quản Lý - MIS", "IT Support/Network"),
            ("Nhân Viên Kỹ Thuật BTS (Viễn Thông)", "IT Support/Network"),
            ("Kỹ Sư Quản Trị Hạ Tầng", "DevOps/Cloud"),
            ("SI ENGINEER (Kỹ sư cấp cao triển khai hạ tầng CNTT)", "DevOps/Cloud"),
            ("Chuyên viên Quản lý chất lượng dữ liệu", "Data"),
            ("Trưởng Nhóm Phân Tích Nghiệp Vụ Dữ Liệu", "Data"),
            ("CV/CVC Phát Triển Ứng Dụng", "Software"),
            ("Kỹ Sư Phát Triển Hệ Thống Thanh Toán", "Software"),
            ("Kiến Trúc Sư Giải Pháp (SA)", "Software"),
            ("Chuyên Viên SAP FICO", "Software"),
            ("Trưởng Phòng Phần Cứng Điện Tử Thị Giác", "Embedded"),
            ("Lập trình viên nhúng C/C++", "Embedded"),
            ("Kỹ sư kiểm thử phần mềm", "QA/Test"),
            ("Kỹ sư trí tuệ nhân tạo", "AI/ML"),
        ])

    def test_ba_product(self):
        self.check([
            ("Chuyên Viên Phân Tích Nghiệp Vụ (BA)", "BA/Product"),
            ("Viettel VTS Tuyển BA Lead (Business Analyst Lead), Lương 35–60M", "BA/Product"),
            ("PO (Product Owner) Kết Nối Đối Tác Fintech", "BA/Product"),
            ("CVCC/CVC Scrum Master/ Senior Scrum Master", "BA/Product"),
            ("BUSINESS ANALYST (ServiceNow)", "BA/Product"),
            ("Senior Product Manager, Software", "BA/Product"),
            ("Kravanalytiker", "BA/Product"),
            ("Product Manager* – Artificial Intelligence", "AI/ML"),        # AI/ML vẫn đứng đầu
            ("Senior Product Marketing Manager", "Khác"),                   # marketing không phải IT
            ("Chuyên viên Phân tích kinh doanh (Senior)", "Khác"),
            ("Brand Manager (Quản Lý Nhãn Hàng)", "Khác"),
        ])

    def test_recruiting_verb_is_not_hr(self):
        # "Tuyển dụng ..." ở đầu là động từ, không phải nghề tuyển dụng
        self.check([("Tuyển Dụng Lập Trình Viên Java", "Software"),
                    ("Chuyên Viên Tuyển Dụng IT", "Khác")])

    def test_non_it_stays_other(self):
        self.check([
            ("Kế Toán Trưởng", "Khác"),
            ("Chuyên Viên Kinh Doanh Sản Phẩm và Giải Pháp Cntt/Ai", "Khác"),
            ("Trưởng Phòng Marketing", "Khác"),
            ("An Ninh Vật Lý Và Quản Lý Tài Sản Mang Ra Vào", "Khác"),
            ("Kỹ sư hạ tầng giao thông", "Khác"),
            ("Account Executive", "Khác"),
            ("Senior Electrical Design Engineer (Data Center)", "Khác"),
        ])

    def test_foreign_titles(self):
        self.check([
            ("SOC Analyst", "Security"),
            ("SoC Digital Design Engineer, Multimedia Lab", "Embedded"),
            ("Systemutvecklare", "Software"),
            ("Testare", "QA/Test"),
            ("Systemadministratör", "IT Support/Network"),
            ("SAP ABAP Entwickler (m/w/d)", "Software"),
            ("Mechanikentwickler Tool- und Handhabungssysteme (m/w/d)", "Khác"),
            ("Middle/ Senior Ruby On Rails - Hybrid working", "Web/Full-stack"),
            ("Forward Deployed Engineer", "Software"),
            ("Software Engineer, Backend", "Web/Full-stack"),   # quy tắc cũ vẫn giữ
            ("Engineering Manager - Compilers", "Software"),
            ("Software Development Engineer in Test", "QA/Test"),
            ("Senior Penetration Tester", "Security"),
            ("Software Developer (Node JS)", "Web/Full-stack"),
        ])

    def test_ai_as_domain_does_not_override_function(self):
        self.check([
            ("Senior Full Stack Developer (AI-first)", "Web/Full-stack"),
            ("Senior Product Manager - AI Services", "BA/Product"),
            ("Android Engineer – AI-Assisted Development", "Mobile"),
            ("AI Engineer", "AI/ML"),
            ("Chuyên Viên Lập Trình AI (AI Developer)", "AI/ML"),
            ("Forward Deployed Engineer, Generative AI", "AI/ML"),
            ("Head of Enterprise AI Governance", "AI/ML"),     # không nói chức năng khác: vẫn là AI/ML
        ])

    def test_role_names_unique_and_end_with_other(self):
        self.assertEqual(len(normalize.ROLE_NAMES), len(set(normalize.ROLE_NAMES)))
        self.assertEqual(normalize.ROLE_NAMES[-1], "Khác")
        self.assertEqual(len(normalize.ROLE_NAMES), 12)

    def test_not_a_string(self):
        self.assertEqual(classify_role(None), "Khác")


class RoleFromDescriptionTest(unittest.TestCase):
    DEVOPS = "Kubernetes and Terraform daily. Our DevOps team runs cloud infra, CI/CD and SRE on-call. AWS."

    def test_technical_title_in_khac_uses_description(self):
        self.assertEqual(normalize.classify_role_full("Principal Engineer", self.DEVOPS), ("DevOps/Cloud", True))

    def test_title_that_already_has_a_role_is_kept(self):
        self.assertEqual(normalize.classify_role_full("QA Engineer", self.DEVOPS), ("QA/Test", False))

    def test_non_technical_title_is_not_guessed(self):
        # "Director" không phải chức danh kỹ thuật -> không đoán, dù mô tả nhắc DevOps nhiều
        self.assertEqual(normalize.classify_role_full("Director", self.DEVOPS), ("Khác", False))

    def test_not_it_title_is_never_guessed(self):
        self.assertEqual(normalize.classify_role_full("Data Entry Specialist", self.DEVOPS), ("Khác", False))
        self.assertEqual(normalize.classify_role_full("Warehouse Technician", self.DEVOPS), ("Khác", False))

    def test_weak_or_mixed_description_stays_khac(self):
        self.assertEqual(normalize.classify_role_full("Engineer", "We use AWS."), ("Khác", False))
        mixed = "Kubernetes, Terraform, DevOps. Selenium, test automation, QA."
        self.assertEqual(normalize.classify_role_full("Engineer", mixed), ("Khác", False))

    def test_bare_it_or_ai_in_description_does_not_count(self):
        text = "IT IT IT AI AI AI. Our IT department uses AI."
        self.assertIsNone(normalize.role_from_description("Engineer", text))

    def test_missing_description(self):
        self.assertEqual(normalize.classify_role_full("Engineer", None), ("Khác", False))
        self.assertEqual(normalize.classify_role_full("Engineer", ""), ("Khác", False))


class LevelTest(unittest.TestCase):
    def test_vietnamese_levels(self):
        for title, level in [("CVCC Phát Triển Ứng Dụng", "Senior"), ("Chuyên Viên Cao Cấp Kiểm Soát", "Senior"),
                             ("Phó Phòng Thanh Toán Điện Tử", "Manager+"), ("Trưởng Bộ Phận IT", "Manager+"),
                             ("Kiến Trúc Sư Giải Pháp", "Lead/Staff"), ("Lập trình viên", "Không ghi rõ")]:
            with self.subTest(title=title):
                self.assertEqual(classify_level(title), level)


class RegionTest(unittest.TestCase):
    def test_local_place_names(self):
        for location, region in [("Malmö, Skåne län, Sverige", "Châu Âu"), ("SF / NYC", "Mỹ"),
                                 ("Quận 1, Hồ Chí Minh", "TP.HCM"), (None, "Khác"),
                                 ("Islandwide, Singapore", "Châu Á"), ("Zirakpur, India; Full-time", "Châu Á"),
                                 ("Hong Kong; Full Time; Visa", "Châu Á")]:
            with self.subTest(location=location):
                self.assertEqual(classify_region(location), region)

    def test_country_codes(self):
        self.assertEqual([region_from_country(c) for c in ("SG", "JP", "DE", "US", "BR")],
                         ["Châu Á", "Châu Á", "Châu Âu", "Mỹ", "Khác"])


class CurrencyTest(unittest.TestCase):
    def test_detect(self):
        for text, code in [("4000 - 6000 sgd/monthly", "SGD"), ("s$5,000", "SGD"), ("ca$130k-ca$240k", "CAD"),
                           ("$185k (sf), ca$170k (toronto)", "USD"), ("r$ 30,000", "BRL"), ("€60k", "EUR"),
                           ("18tr-25tr ₫/tháng", "VND"), ("$ 18tr-25tr", "VND"), ("220k–300k", None)]:
            with self.subTest(text=text):
                self.assertEqual(detect_currency(text), code)


class SalaryTest(unittest.TestCase):
    def check(self, cases):
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(parse_salary(text, RATES), expected)

    def test_vietnamese_formats_unchanged(self):
        self.check([
            ("10tr-12tr ₫/tháng", (10_000_000, 12_000_000)),
            ("Tới 17tr ₫/tháng", (None, 17_000_000)),
            ("Từ $ 700 /tháng", (18_200_000, None)),
            ("$ 1,000-2,000 /tháng", (26_000_000, 52_000_000)),
            ("20 - 30 triệu", (20_000_000, 30_000_000)),
            ("Từ 250 Triệu 400 Triệu/Năm", (20_833_333, 33_333_333)),
            ("Thỏa thuận", (None, None)),
            (None, (None, None)),
        ])

    def test_iso_code_and_period(self):
        self.check([
            ("4000 - 6000 SGD/monthly", (80_000_000, 120_000_000)),        # MyCareersFuture
            ("120000 - 144000 USD/annual", (260_000_000, 312_000_000)),    # Himalayas
            ("60000 - 72000 EUR/yearly", (150_000_000, 180_000_000)),      # Jobicy
            ("120000 - 120000 CAD/yearly", (190_000_000, 190_000_000)),
            ("480000 - 600000 SEK/annual", (100_000_000, 125_000_000)),
            ("$14 - $20/hour", (64_064_000, 91_520_000)),
            ("500 - 500 USD/daily", (286_000_000, 286_000_000)),
            ("2400 - 2400 USD/weekly", (270_400_000, 270_400_000)),
        ])

    def test_symbol_prefixes(self):
        self.check([("S$6,000/month", (120_000_000, 120_000_000)),
                    ("CA$130K-CA$240K + equity", (205_833_333, 380_000_000)),
                    ("£70k + share options", (204_166_667, 204_166_667))])

    def test_currency_without_rate_is_unknown(self):
        # Thiếu tỉ giá thì trả None, không đọc nhầm thành VND
        self.check([("900000 - 1100000 MXN/annual", (None, None)),
                    ("Equity + R$ 30,000 (~US$ 5,280) contest prize", (None, None))])

    def test_hn_who_is_hiring_quirks(self):
        self.check([
            ("220K–300K", (476_666_667, 650_000_000)),                              # không ghi đơn vị: USD/năm
            ("$76k-98k / $22-27/h / $38-54/h", (164_666_667, 212_333_333)),          # chỉ đọc phương án đầu
            ("US: $20/hr + equity; India: USD 1,500/month", (91_520_000, 91_520_000)),
            ("3-month contract, $3,000-6,000/month", (78_000_000, 156_000_000)),     # bỏ "3-month"
            ("$120k USD + 10% equity (+ grow over time)", (260_000_000, 260_000_000)),
            ("$150k + 401k", (325_000_000, 325_000_000)),
            ("Visa + €10k Signing Bonus", (None, None)),                             # tiền thưởng không phải lương
            ("up to ~ $500k", (None, 1_083_333_333)),
        ])

    def test_odd_strings_found_by_hypothesis_do_not_crash(self):
        # Hai chuỗi này từng làm parse_salary báo lỗi (và làm build_db.py dừng), do tests/test_salary_properties.py tìm ra
        self.check([("0,0,0", (None, None)), ("$upto0", (None, None)), ("1,2,3 triệu", (123_000_000, 123_000_000))])

    def test_out_of_range_is_rejected(self):
        self.check([("1 - 1 SGD/monthly", (None, None)), ("6000 - 500000 SGD/monthly", (None, None)),
                    ("500000 - 860000 USD/annual", (None, None))])

    def test_default_rates_come_from_contract(self):
        from jobpulse.contract import RATES_TO_VND
        self.assertEqual(parse_salary("$80k - $100k"), parse_salary("$80k - $100k", RATES_TO_VND))
        self.assertEqual(parse_salary("$80k - $100k", {"USD": 24_000}), (160_000_000, 200_000_000))


def job(id, source="mycareersfuture", title="Java Developer", company="ACME PTE. LTD.", location="Islandwide",
        description="Build payment APIs in Java.", posted_date="2026-12-10"):
    return {"id": id, "source": source, "title": title, "company": company, "location_raw": location,
            "description": description, "posted_date": posted_date}


class DuplicateTest(unittest.TestCase):
    def test_key_ignores_case_punctuation_and_legal_suffix(self):
        self.assertEqual(dedup_key("Senior DevOps Engineer!", "TikTok Pte. Ltd."), dedup_key("senior devops engineer", "TIKTOK"))
        self.assertIsNone(dedup_key("Java Developer", None))

    def test_repost_points_to_earliest(self):
        jobs = [job(1, posted_date="2026-12-17"), job(2, posted_date="2026-12-06"), job(3, posted_date="2026-12-13")]
        self.assertEqual(find_duplicates(jobs), {1: 2, 3: 2})

    def test_same_title_different_description_is_not_duplicate(self):
        # Công ty môi giới đăng cùng tiêu đề cho hai khách hàng khác nhau
        jobs = [job(1), job(2, description="Maintain a core banking system in Java.")]
        self.assertEqual(find_duplicates(jobs), {})

    def test_multi_country_posting_is_duplicate(self):
        jobs = [job(1, source="himalayas", location="Remote - Spain"), job(2, source="himalayas", location="Remote - France")]
        self.assertEqual(find_duplicates(jobs), {2: 1})

    def test_without_description_compare_location(self):
        jobs = [job(1, description=None), job(2, description=None), job(3, description=None, location="Tampines")]
        self.assertEqual(find_duplicates(jobs), {2: 1})

    def test_cross_source_within_window(self):
        jobs = [job(1, source="arbeitnow", company="reddit", description="A"),
                job(2, source="jobicy", company="Reddit", description="B", posted_date="2026-12-20"),
                job(3, source="himalayas", company="Reddit", description="C", posted_date="2027-02-01")]
        self.assertEqual(find_duplicates(jobs), {2: 1})   # tin 3 đăng sau hơn 30 ngày: coi là đợt tuyển mới

    def test_different_company_or_missing_company_never_duplicate(self):
        jobs = [job(1), job(2, company="Other Co"), job(3, company=""), job(4, company="")]
        self.assertEqual(find_duplicates(jobs), {})


if __name__ == "__main__":
    unittest.main()
