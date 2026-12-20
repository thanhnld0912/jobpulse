# JobPulse: nhịp đập thị trường việc làm IT

JobPulse thu thập tin tuyển dụng IT từ nhiều trang và nhiều vùng, rồi chỉ ra **nghề nào đang lên** dựa trên số tin đang tuyển và mức lương.

Dự án nhóm 4 người, viết bằng Python. Hạn báo cáo: **27/12/2026**.

## Chạy thử

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python build_db.py           # tạo data/jobpulse.db từ dữ liệu có sẵn (khoảng 30 giây)
python -m jobpulse.trends    # in bảng nghề đang lên
python crawl.py              # crawl thêm dữ liệu mới
```

Không muốn cài Python? Máy có [uv](https://docs.astral.sh/uv/) thì chạy thẳng, không cần tạo `.venv`:

```powershell
$env:PYTHONIOENCODING = "utf-8"
uv run --no-project --with-requirements requirements.txt python build_db.py
```

`data/jobpulse.db` không có trên GitHub. Sau mỗi lần `git pull`, chạy lại `python build_db.py`.

**Crawl tự động:** GitHub Actions (`.github/workflows/crawl.yml`) crawl lúc 7:00 sáng mỗi ngày và tự commit vào `data/crawled/`. Muốn crawl ngay thì vào tab Actions, chọn "Crawl hằng ngày", bấm "Run workflow". GitHub chỉ crawl Arbeitnow, Remotive và VietnamWorks.

**ITviec chạy từ máy A:** ITviec trả lỗi 403 cho máy chủ GitHub nên không crawl trên Actions (theo quy định: gặp 403 thì dừng, không lách). Ở máy nhà vẫn crawl được: A bấm đúp `crawl_itviec.bat` mỗi ngày (hoặc đặt lịch bằng Task Scheduler). File này tự `git pull`, crawl ITviec rồi commit và push `data/crawled/itviec/`. Cần có [uv](https://docs.astral.sh/uv/) và git đã đăng nhập.

## Dữ liệu có sẵn

| Thư mục | Nội dung | Số tin |
|---|---|---|
| `data/history/headcount_it_2026.csv.gz` | Tin IT đăng từ 04/2026 đến 19/10/2026, chủ yếu ở Mỹ; dùng làm dữ liệu xu hướng chính | 227.402, trong đó 55.617 có lương |
| `data/crawled/arbeitnow/` | Tin crawl từ Arbeitnow, chủ yếu ở châu Âu, không có lương | 4.357 (crawl ngày 20/12) |
| `data/crawled/remotive/` | Tin remote từ Remotive, có lương | 13 (API miễn phí chỉ trả bấy nhiêu) |
| `data/crawled/vietnamworks/` | Tin Việt Nam: toàn bộ ngành IT và 5 từ khóa của mốc tháng 11; ngày đăng thật, một phần có lương | 746 (crawl ngày 20/12) |
| `data/crawled/runs.csv` | Nhật ký các lần crawl | |
| `data/external/` (**không có trên GitHub**, tải qua Drive) | Tin Việt Nam crawl tháng 11/2026 (mốc để so với tháng 12) và tin có mô tả đầy đủ (tháng 9–10/2026). Xem `data/external/README.md` | 1.051 và 10.000 |

Mỗi file trong `data/crawled/<nguồn>/` là **một lần crawl**, đặt tên theo ngày. `build_db.py` gộp các lần crawl lại: tin thấy lần đầu ngày nào thì ghi vào `first_seen`, thấy lần cuối ngày nào thì ghi vào `last_seen`.

### Các bảng trong database

- `jobs`: tin đã crawl, đã chuẩn hóa. Lương quy về **VND/tháng**.
- `history_jobs`: dữ liệu lịch sử. Lương tính theo **USD/năm**.
- `skills` và `job_skills`: kỹ năng tách từ mô tả công việc.
- `crawl_runs`: lịch sử các lần crawl.
- `vn_baseline_nov`: tin Việt Nam tháng 11 (mốc so sánh), lương VND/tháng.
- `postings_desc`: tin có lương và mô tả đầy đủ, dùng để đếm kỹ năng và train model lương.

Cột `*_derived = 1` nghĩa là giá trị do nhóm **suy ra**, ví dụ ngày đăng tính từ "Đăng 2 tuần trước" hoặc cấp bậc suy từ số năm kinh nghiệm. Báo cáo phải nêu rõ đây là ước lượng.

Cột `role` là nhóm nghề, giá trị `Khác` nghĩa là không phải việc IT. Các cột còn lại gồm `level` (cấp bậc), `region` (vùng), `posted_date` (ngày đăng).

## Cấu trúc

```
jobpulse/
  contract.py          định dạng chung của 1 tin, danh sách vùng, tỉ giá   (cả nhóm, chỉ sửa khi đồng ý)
  crawlers/base.py     BaseCrawler: robots.txt, nghỉ giữa request, thử lại, ghi file   (A)
  crawlers/*.py        mỗi trang một crawler: vietnamworks, itviec (A, xong), saramin (A)
                       topcv.py: bỏ, TopCV chặn bằng Cloudflare (403) từ 20/12
  normalize.py         regex tách lương, nhóm nghề, cấp bậc, vùng, kỹ năng (B)
  trends.py            điểm "đang lên"                                      (C)
web/                   ứng dụng Flask, chưa có                              (D)
crawl.py               chạy crawler
build_db.py            tạo database                                         (B)
tools/make_history.py  tạo lại dữ liệu lịch sử (cần pandas, pyarrow)
```

## Cách tính "đang lên"

Phép so sánh dùng 2 giai đoạn liền nhau, theo ngày đăng:

- **Tăng tỉ trọng:** phần trăm tin của nghề trong giai đoạn gần so với giai đoạn trước. Dùng tỉ trọng thay vì số tin tuyệt đối, vì tin cũ đã đóng sẽ không còn thấy khi crawl.
- **Tăng lương:** thay đổi của lương trung vị.
- **Điểm** = 0,6 × tăng tỉ trọng + 0,4 × tăng lương. Bỏ qua nhóm có quá ít tin.

Kết quả hiện tại trên dữ liệu lịch sử, so sánh 28 ngày đến 19/10 với 28 ngày trước đó: Web/Full-stack lên mạnh nhất, Embedded giảm mạnh nhất.

Arbeitnow chỉ giữ tin trong khoảng 7 ngày gần nhất, nên **phải crawl mỗi ngày** đến 26/12 mới có đủ 2 tuần để so (GitHub Actions lo việc này). VietnamWorks giữ tin khoảng 30 ngày, nên một lần crawl đã có tin đăng cả tháng 11 và tháng 12.

## Chia việc

Cập nhật 20/12 (lần 2): phần crawl đã xong và chạy tự động (VietnamWorks, ITviec, Arbeitnow, Remotive). A chỉ còn theo dõi crawl hằng ngày; phần còn lại chia cho B, C, D. Mỗi người làm trên nhánh riêng, gộp vào `main` bằng pull request.

| Người | Việc | File của mình | Xong khi |
|---|---|---|---|
| **A** | 1. Theo dõi crawl tự động mỗi sáng (tab Actions), chạy `crawl_itviec.bat` mỗi ngày. Trang nào đổi giao diện hoặc chặn thì sửa crawler hoặc bỏ nguồn đó. 2. Lấy mô tả đầy đủ cho VietnamWorks: hiện mỗi tin chỉ có khoảng 770 ký tự (tin tháng 11 khoảng 5.200), nên đếm thiếu kỹ năng và B khó xếp nhóm nghề. 3. Crawler Saramin (robots.txt cho phép trang tin tuyển dụng, kiểm tra lại trước khi viết) | `jobpulse/crawlers/`, `.github/workflows/crawl.yml`, `crawl_itviec.bat` | 21/12: mô tả VietnamWorks đầy đủ, hoặc ghi rõ vì sao không lấy được. 22/12: Saramin chạy. Đến 26/12, ngày nào cũng có dữ liệu mới |
| **B** | 1. Thêm quy tắc tiếng Việt vào `normalize.py`: khoảng một nửa tin VietnamWorks đang rơi vào `Khác`, ví dụ "Kỹ sư Nền tảng Dữ liệu", "Chuyên viên Phân tích dữ liệu". 2. Thêm `itviec` vào `SOURCE_DEFAULT_REGION` trong `contract.py` (báo cả nhóm trước). 3. Các hàm thêm/sửa/xóa nguồn cho trang Admin | `jobpulse/normalize.py`, `build_db.py`, `jobpulse/crud.py` | 21/12: tỉ lệ `Khác` của VietnamWorks giảm rõ, có số liệu trước và sau. 23/12: hàm CRUD có test |
| **C** | 1. Nghề đang lên cho dữ liệu Việt Nam (`trends.py` hiện so 7 ngày, chưa tách Việt Nam). 2. So sánh Việt Nam tháng 11 với tháng 12: bảng `vn_baseline_nov` so với tin VietnamWorks, chỉ trong 5 nghề dữ liệu/AI. 3. Kỹ năng tăng nhanh. 4. Model dự đoán lương (train trên `postings_desc`) | `jobpulse/trends.py`, `jobpulse/vn_compare.py`, `jobpulse/skills_trend.py`, `jobpulse/salary_model.py` | 23/12: có bảng kết quả 1, 2, 3. 24/12: model có sai số (MAE) trên tập test |
| **D** | 1. Nhận phần nền web ở nhánh `feat/web-base` (đã có 3 trang chạy được: Tổng quan, Chi tiết nghề, Lịch sử crawl), gộp vào `main`. 2. Thêm biểu đồ (Chart.js), bộ lọc theo vùng. 3. Hiển thị kết quả của C. 4. Trang Admin thêm/sửa/xóa nguồn bằng hàm của B. 5. Không bắt buộc: đưa lên Vercel (hướng dẫn trong README ở nhánh `feat/web-base`) | `web/` | 23/12: Dashboard có biểu đồ, số liệu thật. 24/12: đủ 3 trang và Admin |

Cách phối hợp giữa các phần:
- **C → D:** C viết hàm trả về list/dict (giống `rising_roles`), D chỉ gọi hàm và vẽ. D không viết SQL phân tích trong web.
- **B → D:** B viết hàm CRUD trong `jobpulse/crud.py`, D gọi hàm đó từ trang Admin.
- **B sửa `normalize.py` thì số liệu của C và D đổi theo.** Sau khi gộp, B báo cả nhóm chạy lại `build_db.py`.
- Gặp lỗi crawl hoặc thiếu dữ liệu thì báo A.

### Thuyết trình

Mỗi người nói phần mình làm, thời gian bằng nhau, và tự trả lời câu hỏi về phần đó.

| Thứ tự | Người | Nội dung |
|---|---|---|
| 1 | A | Bài toán. Lấy dữ liệu từ đâu, tôn trọng robots.txt, vì sao bỏ TopCV (Cloudflare 403), CareerViet và LinkedIn (robots.txt cấm), vì sao ITviec chạy ở máy nhà, crawl tự động mỗi ngày bằng GitHub Actions, số tin thu được theo ngày |
| 2 | B | Từ dữ liệu thô đến database: ví dụ "Đăng 2 tuần trước" đổi thành ngày, "$ 1,000-1,500 /tháng" đổi thành VND, tỉ lệ `Khác` trước và sau khi sửa quy tắc, sơ đồ các bảng |
| 3 | C | Kết quả: nghề nào đang lên ở Việt Nam và trên thế giới, tháng 12 so với tháng 11, kỹ năng tăng nhanh, model lương sai số bao nhiêu |
| 4 | D | Demo web trực tiếp, hạn chế của dự án, hướng phát triển |

Mỗi người làm slide và viết chương báo cáo cho phần mình; D ghép slide, C ghép báo cáo.

## Lịch

| Ngày | Mốc phải xong |
|---|---|
| 20/12 | Crawl tự động chạy với VietnamWorks, ITviec, Arbeitnow, Remotive (xong). Nền web có ở nhánh `feat/web-base` |
| 21/12 | B: tỉ lệ `Khác` giảm rõ. D: gộp `feat/web-base` vào `main`, ai cũng chạy được web ở máy |
| 22/12 | A: crawler Saramin chạy |
| 23/12 | C: có kết quả nghề đang lên ở Việt Nam, tháng 11 so với tháng 12, kỹ năng tăng nhanh. D: Dashboard có biểu đồ |
| 24/12 | Đủ tính năng: chi tiết nghề, Admin, model lương |
| 25/12 | **Tối nay dừng thêm tính năng**, chỉ sửa lỗi. Mỗi người nộp slide phần mình |
| 26/12 | Crawl lần cuối, ghép báo cáo và slide, tập thuyết trình cả nhóm ít nhất 1 lần |
| 27/12 | Báo cáo |

## Quy tắc làm việc

- **Mỗi người làm trên nhánh riêng, trong thư mục của mình.** Dặn Claude không sửa file của người khác.
- **Không ai tự commit `data/crawled/`.** GitHub Actions crawl lúc 7:00 mỗi sáng và tự commit. Ngoại lệ duy nhất: A commit dữ liệu ITviec bằng `crawl_itviec.bat`. Mỗi sáng `git pull` rồi chạy lại `build_db.py`. Muốn thử crawler mới ở máy thì được, nhưng đừng commit file dữ liệu sinh ra.
- **Đặt tên nhánh và commit theo [Conventional Commits](https://www.conventionalcommits.org/), viết bằng tiếng Anh.**
  - Nhánh: `<loại>/<mô-tả-ngắn>`, ví dụ `feat/saramin-crawler`, `fix/role-rules`, `docs/report`.
  - Commit: `<loại>(<phạm vi>): <mô tả>`, viết thường, thể mệnh lệnh, không chấm cuối, ví dụ `feat(crawler): add Saramin crawler`, `fix(normalize): map "Kỹ sư dữ liệu" to Data Engineer`.
  - Loại: `feat` (tính năng mới), `fix` (sửa lỗi), `docs` (README, báo cáo), `refactor`, `test`, `ci` (GitHub Actions), `chore` (việc vặt, dữ liệu crawl).
  - Phạm vi thường dùng: `crawler`, `crawl`, `normalize`, `db`, `trends`, `web`, `readme`, `data`.
- **Ghép code lúc 21h mỗi tối** và chạy thử cả luồng.
- **Mỗi người phải giải thích được code mình nộp.**
- **Khi crawl:** tuân thủ robots.txt, nghỉ ít nhất 3 giây giữa các request. Nếu gặp 403 hoặc Cloudflare thì dừng, không tìm cách vượt qua. CareerViet cấm `/vi/jobs/*` nên nhóm không crawl trang này. TopCV chặn bằng Cloudflare (kiểm tra ngày 20/12) nên cũng không crawl. LinkedIn cấm mọi bot không được cho phép trong robots.txt và điều khoản sử dụng nên không crawl.

## Nguồn dữ liệu và giấy phép

- **Headcount Labs, Tech and Software Jobs** (https://huggingface.co/datasets/HeadcountLabs/tech-jobs), giấy phép ODbL 1.0. Phải ghi nguồn "Headcount Labs" trên web và trong báo cáo.
- **Arbeitnow Job Board API** (https://www.arbeitnow.com/blog/job-board-api): API miễn phí. Phải ghi nguồn và dẫn link về tin gốc.
- **Remotive API** (https://remotive.com/api-documentation): phải ghi nguồn và dẫn link về tin gốc, không đăng lại tin lên trang tuyển dụng khác, chỉ gọi vài lần mỗi ngày.
- **VietnamWorks** (https://www.vietnamworks.com): dùng API tìm kiếm công khai mà trang web gọi, mỗi ngày một lần, nghỉ 3 giây giữa các request. Phải ghi nguồn và dẫn link về tin gốc.

Mô tả công việc thuộc quyền của nhà tuyển dụng. Repo này chỉ dùng cho mục đích học tập, nên để ở chế độ **Private**. Web chỉ hiển thị số liệu tổng hợp và link về tin gốc, không đăng lại nguyên văn tin tuyển dụng.
