"""Chuẩn hóa tin thô: lương, nhóm nghề, cấp bậc, vùng, kỹ năng (người B phụ trách).

Tất cả đều dựa trên regex nên chỉ đúng gần đúng. Khi thấy tin bị xếp sai, thêm hoặc sửa mẫu ở đây.
"""
import re

from jobpulse.contract import RATES_TO_VND

# ---------------------------------------------------------------- nhóm nghề
# Thứ tự quan trọng: lấy nhóm đầu tiên khớp với tiêu đề (Security đứng trước Data: "Bảo mật dữ liệu" là Security).
# Mỗi nhóm gồm: mẫu tiếng Anh, mẫu tiếng Việt, rồi vài từ tiếng Đức/Thụy Điển/Pháp (Arbeitnow, JobTech).
# history_jobs đã tính sẵn theo 10 nhóm (chưa có BA/Product): so sánh với dữ liệu lịch sử thì bỏ nhóm BA/Product,
# hoặc tạo lại dữ liệu lịch sử bằng tools/make_history.py.
ROLES = [
    # Chữ "AI" đứng riêng chỉ là lĩnh vực ("Full-Stack Engineer (AI)" vẫn là Web) nên xét ở nhóm "AI/ML" thứ hai bên dưới;
    # ở đây chỉ giữ các mẫu chắc chắn là nghề AI.
    ("AI/ML", r"machine learning|\bml\b|mlops|computer vision|vision computer|deep learning|\bllms?\b|\bnlp\b"
              r"|artificial intelligence|\bagentic\b|gen ?ai\b|generative ai|aigc|(?-i:\bAI\b)[- ]model"
              r"|(?-i:\bAI\b) (?:tech )?(?:engineer|developer|researcher|research|scientist|architect|solution|specialist|expert|lead)"
              r"|trí tuệ nhân tạo|học máy|thị giác máy tính|xử lý ngôn ngữ|(?:lập trình|chuyên gia|kỹ sư) (?-i:\bAI\b)"),
    ("Security", r"cyber|(?:it|information|cloud|application|network|product) security"
                 r"|security (?:\w+ )?(?:engineer|analyst|architect|specialist|consultant)|pentest|penetration test|identity (?:engineer|and access)|\biam\b|(?-i:\bSOC\b)|\bsiem\b|threat|incident response"
                 r"|bảo mật|an ninh mạng|an toàn thông tin|an ninh thông tin"
                 r"|informationssicherheit|it-sicherheit|informationssäkerhet|it-säkerhet"),
    ("Data", r"\bdata (?:engineer|scientist|analyst|architect|platform|engineering|science|analytics)|data analy"
             r"|\bdata (?:ops|specialist|services|manager|governance|quality|steward|warehouse|management|migration)"
             r"|master data|analytics engineer|business intelligence|(?-i:\bBI\b)|database|\bdba\b|\betl\b"
             r"|(?<!trung tâm )dữ liệu|thống kê"),
    ("DevOps/Cloud", r"dev(?:sec)?ops|\bsre\b|site reliability|reliability engineer|cloud|platform engineer|kubernetes"
                     r"|\binfrastructure (?:engineer|lead|manager|architect|specialist|administrator)|head of infrastructure"
                     r"|virtuali[sz]ation|vmware"
                     r"|điện toán đám mây|ảo hóa|quản trị hạ tầng|hạ tầng (?:cntt|it\b|công nghệ|mạng|hệ thống|máy chủ|đám mây)"),
    ("QA/Test", r"(?-i:\bQA\b|\bQC\b)|tester|\bsdet\b|test automation|automation test|manual test"
                r"|\b(?:software |system |qa )?test(?:ing)? (?:engineer|analyst|lead|manager|specialist)|engineer in test"
                r"|kiểm thử|kiểm định phần mềm|testare|testutvecklare|softwaretest"),
    ("Embedded", r"embedded|firmware|hardware (?:design|engineer|development)|(?-i:\bSoC\b)|\basic\b|\bfpga\b|\bpcba?\b|\bsi/pi\b|semiconductor"
                 r"|nhúng|phần cứng|vi mạch|bán dẫn|hårdvara|inbyggda system"),
    ("Mobile", r"\bios\b|android|mobile (?:\w+ )?(?:engineer|developer|lead)|flutter|react native"),
    ("Web/Full-stack", r"full[- ]?stack|front[- ]?end|back[- ]?end|\bweb (?:developer|engineer|application)|\bphp\b|\.net\b"
                       r"|reactjs|node\.? ?js|laravel|ruby on rails|\brails\b|magento|wordpress|angular|\bvue\b|vue\.?js"
                       r"|webentwickl|webb?utveckl"),
    # BA/Product đứng trước IT Support và Software: "Business Analyst (ServiceNow)", "Product Owner, Workday" là BA/Product
    ("BA/Product", r"business analy|(?-i:\bBA\b|\bPO\b)|product owner|product manager|head of product|scrum master|agile coach"
                   r"|requirements? analyst|phân tích nghiệp vụ|phân tích yêu cầu|quản lý sản phẩm (?:số|công nghệ)"
                   r"|quản trị agile|kravanalytiker|produktägare|produktansvarig"),
    ("AI/ML", r"(?-i:\bAI\b)"),   # "AI" đứng riêng: chỉ khi tiêu đề không nói rõ chức năng khác ở trên
    ("IT Support/Network", r"(?-i:\bIT\b)|\bit[- ](?:systems?|support|specialist|technician|tekniker|infrastructure|operations)"
                           r"|helpdesk|help desk|service desk|desktop (?:support|engineer)|1st line|first line|technical support|support engineer"
                           r"|application support|\bitsm\b|\bmis\b|systems? (?:administrator|admin|engineer|analyst)|\bnetworking\b"
                           r"|network (?:\w+ )?(?:engineer|administrat\w*|admin|architect|specialist|services|operations|technician|consultant)"
                           r"|\bsysadmin\b|\bnoc\b|\bbts\b|telecoms? (?:\w+ )?(?:engineer|technician)|transmission engineer|\bran\b"
                           r"|cntt|công nghệ thông tin|hỗ trợ kỹ thuật|kỹ sư (?:mạng|network)|quản trị mạng|hệ thống mạng|mạng máy tính"
                           r"|quản trị hệ thống|hệ thống thông tin|trung tâm dữ liệu|máy chủ|viễn thông"
                           r"|systemadministrat|systemtekniker|nätverk|netzwerk|serverhall"),
    ("Software", r"software|developer|product engineer|programmer|engineering manager|\bswe\b|solutions? architect|\bjava\b|python|golang|c\+\+|\bdev\b"
                 r"|\brust\b|tech(?:nical)? lead|forward deployed|founding engineer|member of technical staff|\bmts\b"
                 r"|\bsap\b|\berp\b|odoo|dynamics 365|\bd365\b|servicenow|salesforce|workday|\brpa\b"
                 r"|lập trình|phần mềm|phát triển (?:và vận hành )?(?:ứng dụng|hệ thống)|chuyên viên ứng dụng"
                 r"|kiến trúc sư (?:giải pháp|phần mềm|hệ thống)"
                 r"|utvecklare|(?:software|anwendungs|applikations|app|ki)-?entwickl|(?:typo3|abap|java|python|sap) entwickl"
                 r"|développeur|programmierer|mjukvar|informatiker|lösningsarkitekt"),
]
# "Tuyển dụng" đứng đầu tiêu đề tiếng Việt thường là động từ ("Tuyển dụng lập trình viên"), chỉ coi là nghề nhân sự
# khi đi sau chức danh ("Chuyên viên tuyển dụng").
NOT_IT = (r"\bsales\b|go-to-market|\bgtm\b|commercial|außendienst|business develop|marketing|recruit|talent acquisition"
          r"|accountant|real estate|account (?:executive|director)|customer success|teacher|tutor|nurse"
          r"|driver|guard|lawyer|attorney|counsel|data entry|(?<!data )warehouse"
          r"|bán hàng|kinh doanh|(?:chuyên viên|nhân viên|trưởng phòng|trưởng nhóm|phụ trách|cán bộ|giám đốc) tuyển dụng"
          r"|nhân sự|kế toán|bất động sản|giáo viên|tài xế|bảo vệ|nhập liệu|kho vận")
OTHER_ROLE = "Khác"
# Tên các nhóm nghề, không trùng, theo thứ tự ưu tiên, cuối cùng là "Khác". Web/Admin dùng danh sách này làm bộ lọc
# (đừng lấy từ ROLES vì "AI/ML" có hai dòng mẫu).
ROLE_NAMES = tuple(dict.fromkeys(name for name, _ in ROLES)) + (OTHER_ROLE,)

LEVELS = [
    ("Intern", r"\bintern(?:ship)?\b|thực tập|co-op|trainee"),
    ("Manager+", r"\bmanager\b|director|\bhead of\b|\bvp\b|vice president|\bchief\b|trưởng phòng|phó phòng|giám đốc|quản lý"
                 r"|trưởng (?:bộ phận|ban|khối|trung tâm)"),
    ("Lead/Staff", r"\blead\b|leader|\bstaff\b|principal|architect|trưởng nhóm|kiến trúc sư"),
    ("Senior", r"\bsenior\b|\bsr\.?\b|\biii\b|chuyên gia|\bcvcc\b|(?:chuyên viên|kỹ sư) cao cấp|cấp cao"),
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


# ---- đọc mô tả khi tiêu đề không đủ
# Tiêu đề có danh từ chỉ việc kỹ thuật nhưng không khớp nhóm nào ("Principal Engineer", "Tekniker", "Systemspecialist")
# thì đếm các mẫu nghề trong mô tả. Không dùng cho tiêu đề không phải việc kỹ thuật ("Director", "Partner Manager"):
# mô tả của công ty AI nhắc "AI" khắp nơi, kể cả tin tuyển nhân sự.
_TECH_TITLE_RE = re.compile(r"engineer|engineering|developer|technician|tekniker|ingenjör|ingenieur|kỹ sư|kỹ thuật viên"
                            r"|programmer|architect|administrat|konsult|consultant|specialist|chuyên viên", re.I)
_BARE_AI, _BARE_IT = r"(?-i:\bAI\b)", r"(?-i:\bIT\b)|"   # chữ "AI"/"IT" đứng riêng: quá phổ biến trong mô tả
_DESC_ROLE_RE = [(name, re.compile(p.replace(_BARE_IT, ""), re.I)) for name, p in ROLES if p != _BARE_AI]
DESC_MIN_HITS = 4        # nghề đứng đầu phải khớp ít nhất chừng này lần trong mô tả
DESC_DOMINANCE = 2       # và gấp ít nhất chừng này lần nghề đứng thứ hai
DESC_CHARS = 3000        # chỉ đọc phần đầu mô tả


def role_from_description(title, description):
    """Nhóm nghề đoán từ mô tả, chỉ khi tiêu đề là việc kỹ thuật mà quy tắc tiêu đề xếp "Khác". Không đoán được: None.

    Chấm tay 40 tin ngẫu nhiên (22/12/2026): 72,5% đúng nhóm, 87,5% đúng là việc IT, nên kết quả luôn đánh dấu là suy ra.
    """
    if classify_role(title) != OTHER_ROLE or _NOT_IT_RE.search(title or "") or not _TECH_TITLE_RE.search(title or ""):
        return None
    text = description[:DESC_CHARS] if isinstance(description, str) else ""
    counts = sorted(((len(rx.findall(text)), name) for name, rx in _DESC_ROLE_RE), reverse=True)
    (best, name), (second, _) = counts[0], counts[1]
    return name if best >= DESC_MIN_HITS and best >= DESC_DOMINANCE * second else None


def classify_role_full(title, description=None):
    """(nhóm nghề, có_phải_suy_ra): theo tiêu đề; tiêu đề không đủ thì đọc thêm mô tả (suy_ra = True).

    >>> classify_role_full("Backend Developer", "...")
    ('Web/Full-stack', False)
    >>> classify_role_full("Principal Engineer", "Kubernetes, Terraform. Our DevOps team runs cloud and SRE on-call.")
    ('DevOps/Cloud', True)
    """
    role = classify_role(title)
    if role == OTHER_ROLE and (guess := role_from_description(title, description)):
        return guess, True
    return role, False


def classify_level(title):
    title = title if isinstance(title, str) else ""
    for name, rx in _LEVEL_RE:
        if rx.search(title):
            return name
    return UNKNOWN_LEVEL


# ---------------------------------------------------------------- vùng
ASIA = "Châu Á"
_REGION_RULES = [
    ("Remote", r"\bremote\b|anywhere|worldwide|từ xa"),
    ("Hà Nội", r"hà nội|ha noi|hanoi"),
    ("TP.HCM", r"hồ chí minh|ho chi minh|\bhcm\b|tp\.? ?hcm|sài gòn|saigon"),
    ("Đà Nẵng", r"đà nẵng|da nang|danang"),
    ("Việt Nam khác", r"việt nam|vietnam|viet nam|bình dương|đồng nai|hải phòng|cần thơ|bắc ninh|hưng yên|long an"),
    ("Mỹ", r"\busa?\b|united states|america|new york|california|texas|washington|seattle|san francisco|boston|chicago"
           r"|\bnyc\b|\bsf\b|bay area|los angeles|austin|denver|atlanta|palo alto|mountain view|san jose|san diego"),
    ("Châu Âu", r"europe|\beu\b|germany|deutschland|berlin|munich|münchen|hamburg|frankfurt|cologne|köln|stuttgart"
                r"|düsseldorf|london|united kingdom|\buk\b|england|paris|france|amsterdam|netherlands|zürich|zurich"
                r"|switzerland|vienna|wien|austria|madrid|barcelona|spain|lisbon|portugal|dublin|ireland|warsaw|poland"
                r"|prague|stockholm|sweden|copenhagen|denmark|oslo|norway|helsinki|finland|brussels|belgium|milan|rome|italy"
                r"|sverige|göteborg|malmö|schweiz|österreich|nederland|danmark|norge|suomi|españa|polska"),
    (ASIA, r"singapore|japan|tokyo|osaka|korea|seoul|china|beijing|shanghai|shenzhen|hong kong|taiwan|taipei|india\b"
           r"|bangalore|bengaluru|mumbai|hyderabad|pune|delhi|thailand|bangkok|malaysia|kuala lumpur|indonesia|jakarta"
           r"|philippines|manila|cambodia|phnom penh"),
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

# Mã tiền hay gặp trong tin nước ngoài. Mã nào chưa có tỉ giá trong contract.RATES_TO_VND thì parse_salary
# trả (None, None), không đoán bừa thành VND.
CURRENCY_CODES = ("USD EUR GBP SGD SEK CAD AUD NZD CHF NOK DKK PLN CZK HUF RON INR KRW JPY CNY HKD TWD"
                  " PHP IDR MYR THB MXN BRL COP ZAR AED ILS TRY").split()
_CODE_RE = re.compile(r"(?<![a-z])(" + "|".join(c.lower() for c in CURRENCY_CODES) + r")(?![a-z])")
# Ký hiệu: lấy ký hiệu xuất hiện sớm nhất; cùng chỗ thì ký hiệu dài hơn ("s$" chứ không phải "$")
_SYMBOLS = (("s$", "SGD"), ("ca$", "CAD"), ("c$", "CAD"), ("au$", "AUD"), ("a$", "AUD"), ("nz$", "NZD"),
            ("hk$", "HKD"), ("us$", "USD"), ("r$", "BRL"), ("€", "EUR"), ("£", "GBP"), ("₹", "INR"), ("₩", "KRW"),
            ("$", "USD"))
_VND_RE = re.compile(r"\d\s*(?:tr|triệu)(?![a-zà-ỹ])|vnd|₫|đồng")
# Phần không phải lương: "+ 401k", "+ .5 - 2% equity", "3-month contract"
_NOISE_RE = re.compile(r"\b401\s*\(?k\)?|[\d.,]+\s*%|\b\d+\s*-\s*months?\b|\b\d+\s+months?\s+(?:contract|internship)")
# Nhiều phương án lương trong một chuỗi ("$76k-98k / $22-27/h", "US: $20/hr; India: ...") hoặc phần cộng thêm
# ("$150k + equity"): chỉ đọc phương án đầu tiên có số, bỏ qua phần thưởng ("Visa + €10k Signing Bonus").
_SPLIT_RE = re.compile(r";|\|| \+ |\s/\s(?=[$€£\d])")
_EXTRA_RE = re.compile(r"bonus|prize|equity|stock|cổ phần|thưởng")
MAX_SALARY_VND = 1_300_000_000   # VND/tháng, khoảng 600.000 USD/năm, cùng mức trần với tools/make_history.py
_PERIODS = (   # (mẫu, hệ số nhân để ra lương tháng)
    (r"năm|year|\byr\b|annum|annual|\bp\.?a\b", 1 / 12),
    (r"giờ|hour|/ ?h\b|\bhr\b|hourly", 176),
    (r"ngày|/ ?day\b|daily|per day", 22),
    (r"tuần|week", 52 / 12),
    (r"tháng|month|/ ?mo\b", 1),
)


def _to_number(text):
    """'12.000.000' -> 12000000, '1,300' -> 1300, '1,5' -> 1.5, '1,2,3' -> 123 (nhiều dấu lạ: coi là dấu nghìn)"""
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", text) or len(re.findall(r"[.,]", text)) > 1:
        return float(re.sub(r"[.,]", "", text))
    return float(text.replace(",", "."))


def detect_currency(text):
    """Mã tiền của chuỗi lương (đã viết thường), hoặc None nếu chuỗi không ghi.

    >>> detect_currency("4000 - 6000 sgd/monthly"), detect_currency("$ 18tr-25tr"), detect_currency("s$5,000")
    ('SGD', 'VND', 'SGD')
    """
    if _VND_RE.search(text):   # có trang ghi "$ 18tr-25tr"
        return "VND"
    if m := _CODE_RE.search(text):
        return m.group(1).upper()
    found = [(text.index(symbol), -len(symbol), code) for symbol, code in _SYMBOLS if symbol in text]
    return min(found)[2] if found else None


def parse_salary(text, rates=None):
    """Đổi chữ lương về (min, max) theo VND/tháng. Trả về (None, None) nếu không đọc được.

    `rates` là bảng tỉ giá sang VND, mặc định contract.RATES_TO_VND (truyền vào khi viết test).

    >>> parse_salary("10tr-12tr ₫/tháng")
    (10000000, 12000000)
    >>> parse_salary("$120k - $144k", {"USD": 25_000})         # lương năm -> tháng: 120.000 / 12 x 25.000
    (250000000, 300000000)
    >>> parse_salary("$72k-96k / $22-27/h", {"USD": 25_000})   # chỉ đọc phương án đầu
    (150000000, 200000000)
    >>> parse_salary("Thỏa thuận")
    (None, None)
    """
    if not text or not re.search(r"\d", text):
        return None, None
    rates = RATES_TO_VND if rates is None else rates
    full = text.lower()
    parts = _SPLIT_RE.split(_NOISE_RE.sub(" ", full))
    t = next((part for part in parts if re.search(r"\d", part) and not _EXTRA_RE.search(part)), "")
    matches = _NUM_RE.findall(t)
    if not matches:
        return None, None

    currency = detect_currency(t) or detect_currency(full)
    if currency is None:
        # Không ghi đơn vị tiền. Tin tiếng Việt không ghi lương kiểu "20k", nên "220K-300K" (HN Who is hiring) là USD/năm.
        foreign = any(u.lower() == "k" for _, u in matches) and not re.search(r"tháng|giờ|ngày|năm|tuần", t)
        currency = "USD" if foreign else "VND"
    if currency not in rates:
        return None, None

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

    if len(values) >= 2:
        low, high = sorted(values)
    elif re.search(r"tới|đến|up ?to|upto|\bmax|<", t):
        low, high = None, values[0]
    elif re.search(r"trên|từ|from|\bmin|>|\+", t):
        low, high = values[0], None
    else:
        low = high = values[0]

    # Quy về theo tháng: ưu tiên đơn vị ghi trong chuỗi, không có thì đoán theo độ lớn
    reference = high if high is not None else low
    factor = next((f for pattern, f in _PERIODS if re.search(pattern, t)), None)
    if factor is None:
        if currency != "VND" and reference >= 15_000:   # lương năm kiểu Mỹ/Âu
            factor = 1 / 12
        elif currency != "VND" and reference < 200:     # lương theo giờ
            factor = 176
        else:
            factor = 1

    result = tuple(None if v is None else round(v * factor * rates[currency]) for v in (low, high))
    if any(v is not None and not 1_000_000 <= v <= MAX_SALARY_VND for v in result):
        return None, None   # ngoài 1 triệu - 1,3 tỉ/tháng: coi như đọc sai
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
# Từ khóa phải có trong mô tả thì mới chạy regex (kiểm tra chuỗi nhanh hơn regex rất nhiều).
# Mặc định là tên kỹ năng viết thường; khi thêm kỹ năng có nhiều cách viết thì thêm vào đây.
_SKILL_HINTS = {
    "Go": ("golang", "go"), "PostgreSQL": ("postgres",), "AWS": ("aws", "amazon web"), "GCP": ("gcp", "google cloud"),
    "Kubernetes": ("kubernetes", "k8s"), "CI/CD": ("ci",), "React": ("react",), "Vue": ("vue",), "Node.js": ("node",),
    "Spring": ("spring",), "scikit-learn": ("scikit", "sklearn"), "LLM": ("llm", "large language"),
    "Power BI": ("power",), "Agile": ("agile", "scrum"),
}
# Mẫu không phân biệt hoa thường được so trên chữ đã viết thường (nhanh hơn cờ re.I)
_SKILL_RE = {name: (re.compile(p), name in _CASE_SENSITIVE, _SKILL_HINTS.get(name, (name.lower(),)))
             for name, p in SKILLS.items()}


def extract_skills(text):
    text = text if isinstance(text, str) else ""
    lower = text.lower()
    return [name for name, (rx, case_sensitive, hints) in _SKILL_RE.items()
            if any(h in lower for h in hints) and rx.search(text if case_sensitive else lower)]


# ---------------------------------------------------------------- ngày đăng
_RELATIVE_RE = re.compile(r"(\d+)\s*(giờ|hours?|ngày|days?|tuần|weeks?|tháng|months?)\s*(?:trước|ago)", re.I)
_DAYS_PER_UNIT = {"giờ": 0, "hour": 0, "ngày": 1, "day": 1, "tuần": 7, "week": 7, "tháng": 30, "month": 30}


def parse_posted_date(text, crawled_at):
    """Đổi chữ ngày đăng về (YYYY-MM-DD, có_phải_suy_ra).

    `crawled_at` là ngày crawl (YYYY-MM-DD...), dùng cho kiểu "Đăng 2 tuần trước".
    có_phải_suy_ra = True khi ngày chỉ là ước lượng (ngày tương đối hoặc ngày cập nhật).

    >>> parse_posted_date("05/11/2026", "2026-11-20")
    ('2026-11-05', False)
    >>> parse_posted_date("Đăng 2 tuần trước", "2026-11-20T10:00:00+07:00")
    ('2026-11-06', True)
    >>> parse_posted_date("Posted 3 hours ago", "2026-11-20")
    ('2026-11-20', True)
    """
    from datetime import date, timedelta

    text = (text or "").strip()
    crawl_day = date.fromisoformat(str(crawled_at)[:10])
    if m := _RELATIVE_RE.search(text):
        unit = m.group(2).lower().rstrip("s")
        return (crawl_day - timedelta(days=int(m.group(1)) * _DAYS_PER_UNIT[unit])).isoformat(), True
    if re.search(r"hôm nay|today", text, re.I) and "Cập nhật" not in text:
        return crawl_day.isoformat(), True
    if m := re.search(r"(\d{4})-(\d{2})-(\d{2})", text):
        found, derived = date(*map(int, m.groups())), False
    elif m := re.search(r"Cập nhật:\s*(\d{1,2})[-/](\d{1,2})[-/](\d{4})", text):   # CareerViet: chỉ có ngày cập nhật
        found, derived = date(int(m.group(3)), int(m.group(2)), int(m.group(1))), True
    elif m := re.search(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", text):              # kiểu Việt Nam: ngày/tháng/năm
        found, derived = date(int(m.group(3)), int(m.group(2)), int(m.group(1))), False
    else:
        return None, False
    return (found.isoformat(), derived) if found <= crawl_day else (None, False)


# ---------------------------------------------------------------- hình thức, kinh nghiệm
def normalize_work_type(text):
    """'At office' -> 'onsite', 'Kết hợp ... (Hybrid)' -> 'hybrid'. None nếu không rõ."""
    t = (text or "").lower() if isinstance(text, str) else ""
    if re.search(r"hybrid|kết hợp", t):
        return "hybrid"
    if re.search(r"remote|từ xa", t):
        return "remote"
    if re.search(r"onsite|on-site|văn phòng|at office|trực tiếp|in[_ ]person", t):
        return "onsite"
    return None


def parse_experience(text):
    """'2 năm' -> 2, 'Không yêu cầu' -> 0, '' -> None"""
    t = text if isinstance(text, str) else ""
    if re.search(r"không yêu cầu|no experience|chưa có", t, re.I):
        return 0
    m = re.search(r"\d+", t)
    return int(m.group()) if m and int(m.group()) <= 20 else None


def level_from_experience(years):
    """Ước lượng cấp bậc khi tiêu đề không ghi: dùng khi cần lấp chỗ trống, phải đánh dấu là suy ra."""
    if years is None:
        return None
    return "Junior" if years <= 1 else "Middle" if years <= 4 else "Senior"


EUROPE_CODES = set("AT BE BG CH CY CZ DE DK EE ES FI FR GB GR HR HU IE IS IT LT LU LV MT NL NO PL PT RO SE SI SK".split())
ASIA_CODES = set("SG JP KR CN HK TW IN TH MY ID PH KH LA MM BD PK LK".split())


def region_from_country(code, city=None):
    if code == "US":
        return "Mỹ"
    if code in EUROPE_CODES:
        return "Châu Âu"
    if code == "VN":
        return classify_region(city, "Việt Nam khác")
    if code in ASIA_CODES:
        return ASIA
    return "Khác"


# ---------------------------------------------------------------- tin trùng
# Chữ đuôi pháp nhân bỏ đi khi so tên công ty: "TIKTOK PTE. LTD." = "TikTok"
_COMPANY_SUFFIX_RE = re.compile(r"\b(?:pte|ltd|limited|inc|llc|gmbh|ag|ab|sa|sas|bv|co|corp|corporation|company|plc"
                                r"|công ty|tnhh|cổ phần|cp|jsc)\b")
_NON_WORD_RE = re.compile(r"[\W_]+")
CROSS_SOURCE_DAYS = 30   # tin khác nguồn chỉ coi là trùng nếu ngày đăng cách nhau không quá chừng này ngày


def _norm(text):
    return _NON_WORD_RE.sub(" ", text.lower()).strip() if isinstance(text, str) else ""


def dedup_key(title, company):
    """Khoá so trùng: tiêu đề và tên công ty viết thường, bỏ dấu câu, emoji và đuôi pháp nhân.
    Trả về None khi thiếu tên công ty (không đủ căn cứ để coi là trùng).

    >>> dedup_key("🌍 Senior DevOps Engineer!", "TIKTOK PTE. LTD.")
    ('senior devops engineer', 'tiktok')
    """
    company = _norm(_COMPANY_SUFFIX_RE.sub(" ", _norm(company)))
    return (_norm(title), company) if company else None


def _days_apart(a, b):
    from datetime import date
    if not a or not b:
        return 0   # thiếu ngày đăng: không loại vì lý do ngày
    return abs((date.fromisoformat(a[:10]) - date.fromisoformat(b[:10])).days)


def _same_job(a, b):
    if a["source"] == b["source"]:
        # Cùng nguồn mà khác mã tin: là tin đăng lại (hoặc đăng cho nhiều nước) khi mô tả giống nhau. Không dựa vào
        # địa điểm, vì công ty môi giới ở MyCareersFuture đăng cùng tiêu đề "Islandwide" cho nhiều khách hàng khác nhau.
        desc_a, desc_b = _norm(a.get("description"))[:300], _norm(b.get("description"))[:300]
        if desc_a and desc_b:
            return desc_a == desc_b
        return _norm(a.get("location_raw")) == _norm(b.get("location_raw"))   # thiếu mô tả: đành so địa điểm
    # Khác nguồn: cùng tiêu đề, cùng công ty, đăng gần nhau
    return _days_apart(a.get("posted_date"), b.get("posted_date")) <= CROSS_SOURCE_DAYS


def find_duplicates(jobs):
    """Tìm tin trùng. `jobs` là list dict có id, source, title, company, location_raw, description, posted_date.

    Trả về {id tin trùng: id tin gốc}. Tin gốc là tin đăng sớm nhất trong nhóm (tin đăng lại không được tính
    như tin mới khi so xu hướng). Tin không có trong kết quả là tin gốc hoặc không trùng với tin nào.
    """
    groups = {}
    for job in jobs:
        key = dedup_key(job.get("title"), job.get("company"))
        if key:
            groups.setdefault(key, []).append(job)
    duplicate_of = {}
    for group in groups.values():
        if len(group) < 2:
            continue
        group.sort(key=lambda j: (j.get("posted_date") or "9999", j["id"]))
        originals = []
        for job in group:
            original = next((o for o in originals if _same_job(o, job)), None)
            if original is None:
                originals.append(job)
            else:
                duplicate_of[job["id"]] = original["id"]
    return duplicate_of
