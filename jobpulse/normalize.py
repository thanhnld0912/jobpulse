"""Chuẩn hóa tin thô: lương, nhóm nghề, cấp bậc, vùng, kỹ năng (người B phụ trách).

Tất cả đều dựa trên regex nên chỉ đúng gần đúng. Khi thấy tin bị xếp sai, thêm hoặc sửa mẫu ở đây.
"""
import re

from jobpulse.contract import RATES_TO_VND

# ---------------------------------------------------------------- nhóm nghề
# Thứ tự quan trọng: lấy nhóm đầu tiên khớp với tiêu đề
ROLES = [
    ("AI/ML", r"machine learning|\bml\b|mlops|(?-i:\bAI\b)|trí tuệ nhân tạo|computer vision|deep learning|\bllms?\b|\bnlp\b"),
    ("Data", r"\bdata (?:engineer|scientist|analyst|architect|platform|engineering|science|analytics)|phân tích dữ liệu"
             r"|data analy|\bdata (?:ops|specialist|services|manager|governance)|kỹ sư dữ liệu|kỹ thuật dữ liệu|quản trị dữ liệu|khoa học dữ liệu|analytics engineer|business intelligence|(?-i:\bBI\b)|database|\bdba\b|\betl\b"),
    ("Security", r"cyber|(?:it|information|cloud|application|network|product) security"
                 r"|security (?:\w+ )?(?:engineer|analyst|architect|specialist)|bảo mật|an ninh mạng|an toàn thông tin|pentest"),
    ("DevOps/Cloud", r"dev(?:sec)?ops|\bsre\b|site reliability|cloud|platform engineer|infrastructure engineer|kubernetes"),
    ("QA/Test", r"(?-i:\bQA\b|\bQC\b)|tester|kiểm thử|\bsdet\b|test automation|automation test"),
    ("Embedded", r"embedded|firmware|nhúng"),
    ("Mobile", r"\bios\b|android|mobile (?:\w+ )?(?:engineer|developer)|flutter|react native"),
    ("Web/Full-stack", r"full[- ]?stack|front[- ]?end|back[- ]?end|\bweb (?:developer|engineer)|\bphp\b|\.net\b|reactjs|node\.?js|laravel"),
    ("IT Support/Network", r"(?-i:\bIT\b)|cntt|công nghệ thông tin|helpdesk|help desk|network engineer|kỹ sư mạng|quản trị mạng|quản trị hệ thống"
                           r"|systems? (?:administrator|admin|engineer|analyst)|technical support|hỗ trợ kỹ thuật"),
    ("Software", r"software|developer|product engineer|programmer|lập trình|phần mềm|\bswe\b|solutions? architect|\bjava\b|python|golang|c\+\+|\bdev\b"),
]
NOT_IT = (r"\bsales\b|go-to-market|\bgtm\b|commercial|außendienst|bán hàng|kinh doanh|business develop|marketing|recruit|tuyển dụng|nhân sự|kế toán|accountant"
          r"|real estate|bất động sản|account (?:executive|director)|customer success|teacher|giáo viên|tutor|nurse"
          r"|driver|tài xế|guard|bảo vệ|lawyer|attorney|counsel")
OTHER_ROLE = "Khác"

LEVELS = [
    ("Intern", r"\bintern(?:ship)?\b|thực tập|co-op|trainee"),
    ("Manager+", r"\bmanager\b|director|\bhead of\b|\bvp\b|vice president|\bchief\b|trưởng phòng|giám đốc|quản lý"),
    ("Lead/Staff", r"\blead\b|leader|\bstaff\b|principal|architect|trưởng nhóm"),
    ("Senior", r"\bsenior\b|\bsr\.?\b|\biii\b|chuyên gia"),
    ("Middle", r"\bmiddle\b|\bmid(?:-level)?\b|\bii\b"),
    ("Junior", r"\bjunior\b|\bjr\.?\b|entry[- ]level|fresher|new grad|graduate|mới tốt nghiệp|\bassociate\b"),
]
UNKNOWN_LEVEL = "Không ghi rõ"

_ROLE_RE = [(name, re.compile(p, re.I)) for name, p in ROLES]
_LEVEL_RE = [(name, re.compile(p, re.I)) for name, p in LEVELS]
_NOT_IT_RE = re.compile(NOT_IT, re.I)


def classify_role(title):
    """Nhóm nghề IT đoán từ tiêu đề, hoặc "Khác" nếu không phải việc IT."""
    title = title if isinstance(title, str) else ""
    if _NOT_IT_RE.search(title):
        return OTHER_ROLE
    for name, rx in _ROLE_RE:
        if rx.search(title):
            return name
    return OTHER_ROLE


def classify_level(title):
    title = title if isinstance(title, str) else ""
    for name, rx in _LEVEL_RE:
        if rx.search(title):
            return name
    return UNKNOWN_LEVEL


# ---------------------------------------------------------------- vùng
_REGION_RULES = [
    ("Remote", r"\bremote\b|anywhere|worldwide|từ xa"),
    ("Hà Nội", r"hà nội|ha noi|hanoi"),
    ("TP.HCM", r"hồ chí minh|ho chi minh|\bhcm\b|tp\.? ?hcm|sài gòn|saigon"),
    ("Đà Nẵng", r"đà nẵng|da nang|danang"),
    ("Việt Nam khác", r"việt nam|vietnam|viet nam|bình dương|đồng nai|hải phòng|cần thơ|bắc ninh|hưng yên|long an"),
    ("Mỹ", r"\busa?\b|united states|america|new york|california|texas|washington|seattle|san francisco|boston|chicago"),
    ("Châu Âu", r"europe|\beu\b|germany|deutschland|berlin|munich|münchen|hamburg|frankfurt|cologne|köln|stuttgart"
                r"|düsseldorf|london|united kingdom|\buk\b|england|paris|france|amsterdam|netherlands|zürich|zurich"
                r"|switzerland|vienna|wien|austria|madrid|barcelona|spain|lisbon|portugal|dublin|ireland|warsaw|poland"
                r"|prague|stockholm|sweden|copenhagen|denmark|oslo|norway|helsinki|finland|brussels|belgium|milan|rome|italy"),
]
_REGION_RE = [(name, re.compile(p, re.I)) for name, p in _REGION_RULES]


def classify_region(location, default="Khác"):
    location = location if isinstance(location, str) else ""
    for name, rx in _REGION_RE:
        if rx.search(location):
            return name
    return default


# ---------------------------------------------------------------- lương
_NUM_RE = re.compile(r"(\d+(?:[.,]\d+)*)\s*(k|tr|triệu|m)?(?![a-zà-ỹ])", re.I)


def _to_number(text):
    """'12.000.000' -> 12000000, '1,300' -> 1300, '1,5' -> 1.5"""
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", text):
        return float(re.sub(r"[.,]", "", text))
    return float(text.replace(",", "."))


def parse_salary(text):
    """Đổi chữ lương về (min, max) theo VND/tháng. Trả về (None, None) nếu không đọc được.

    >>> parse_salary("10tr-12tr ₫/tháng")
    (10000000, 12000000)
    >>> parse_salary("$80k - $100k")
    (173333333, 216666667)
    >>> parse_salary("Thỏa thuận")
    (None, None)
    """
    if not text or not re.search(r"\d", text):
        return None, None
    t = text.lower()
    if re.search(r"\d\s*(?:tr|triệu)(?![a-zà-ỹ])|vnd|₫|đồng", t):   # có trang ghi "$ 18tr-25tr"
        currency = "VND"
    elif "$" in t or "usd" in t:
        currency = "USD"
    elif "€" in t or "eur" in t:
        currency = "EUR"
    elif "£" in t or "gbp" in t:
        currency = "GBP"
    else:
        currency = "VND"

    matches = _NUM_RE.findall(t)
    shared_unit = next((u for _, u in reversed(matches) if u), "")  # "20 - 30 triệu": 'triệu' dùng cho cả hai số
    values = []
    for number, unit in matches[:2]:
        value = _to_number(number)
        unit = (unit or shared_unit).lower()
        if unit == "k":
            value *= 1_000
        elif unit in ("tr", "triệu", "m") or (currency == "VND" and value < 1_000):
            value *= 1_000_000
        values.append(value)
    if not values:
        return None, None

    if len(values) >= 2:
        low, high = sorted(values)
    elif re.search(r"tới|đến|up ?to|upto|\bmax|<", t):
        low, high = None, values[0]
    elif re.search(r"trên|từ|from|\bmin|>|\+", t):
        low, high = values[0], None
    else:
        low = high = values[0]

    # Quy về theo tháng
    reference = high or low
    if re.search(r"năm|year|\byr\b|annum|annual", t):
        factor = 1 / 12
    elif re.search(r"giờ|hour|/ ?h\b|\bhr\b", t):
        factor = 176
    elif re.search(r"tháng|month|/ ?mo\b", t):
        factor = 1
    elif currency != "VND" and reference >= 15_000:   # lương năm kiểu Mỹ/Âu
        factor = 1 / 12
    elif currency != "VND" and reference < 200:       # lương theo giờ
        factor = 176
    else:
        factor = 1

    rate = RATES_TO_VND[currency]
    result = tuple(None if v is None else round(v * factor * rate) for v in (low, high))
    if any(v is not None and not 1_000_000 <= v <= 1_000_000_000 for v in result):
        return None, None   # ngoài 1 triệu - 1 tỉ/tháng: coi như đọc sai
    return result


# ---------------------------------------------------------------- kỹ năng
SKILLS = {
    "Python": r"\bpython\b", "Java": r"\bjava\b", "JavaScript": r"\bjavascript\b", "TypeScript": r"\btypescript\b",
    "C++": r"\bc\+\+", "C#": r"\bc#", "Go": r"\bgolang\b|\bGo\b(?=\s*(?:,|/|\)|or\b))", "Rust": r"\bRust\b",
    "Ruby": r"\bruby\b", "PHP": r"\bphp\b", "Kotlin": r"\bkotlin\b", "Swift": r"\bSwift\b", "Scala": r"\bscala\b",
    "SQL": r"\bsql\b", "PostgreSQL": r"\bpostgres(?:ql)?\b", "MySQL": r"\bmysql\b", "MongoDB": r"\bmongodb\b",
    "Redis": r"\bredis\b", "Oracle": r"\boracle\b", "Snowflake": r"\bsnowflake\b", "Databricks": r"\bdatabricks\b",
    "Spark": r"\bspark\b", "Kafka": r"\bkafka\b", "Airflow": r"\bairflow\b", "dbt": r"\bdbt\b",
    "AWS": r"\baws\b|amazon web services", "Azure": r"\bazure\b", "GCP": r"\bgcp\b|google cloud",
    "Docker": r"\bdocker\b", "Kubernetes": r"\bkubernetes\b|\bk8s\b", "Terraform": r"\bterraform\b",
    "Git": r"\bgit\b", "CI/CD": r"\bci\s*/\s*cd\b", "Linux": r"\blinux\b", "React": r"\bReact(?:\.?js)?\b",
    "Angular": r"\bangular\b", "Vue": r"\bvue(?:\.?js)?\b", "Node.js": r"\bnode\.?js\b", "Django": r"\bdjango\b",
    "Flask": r"\bflask\b", "Spring": r"\bspring ?boot\b", ".NET": r"(?<!\w)\.net\b", "Flutter": r"\bflutter\b",
    "PyTorch": r"\bpytorch\b", "TensorFlow": r"\btensorflow\b", "scikit-learn": r"\bscikit-learn\b|\bsklearn\b",
    "Pandas": r"\bpandas\b", "LLM": r"\bllms?\b|large language model", "Power BI": r"\bpower ?bi\b",
    "Tableau": r"\btableau\b", "Excel": r"\bExcel\b", "Agile": r"\bagile\b|\bscrum\b", "SAP": r"\bSAP\b",
}
_CASE_SENSITIVE = {"Go", "Rust", "Swift", "React", "Excel", "SAP"}   # dễ trùng từ tiếng Anh thường
_SKILL_RE = {name: re.compile(p, 0 if name in _CASE_SENSITIVE else re.I) for name, p in SKILLS.items()}


def extract_skills(text):
    return [name for name, rx in _SKILL_RE.items() if rx.search(text or "")]
