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

`data/jobpulse.db` không có trên GitHub. Sau mỗi lần `git pull`, chạy lại `python build_db.py`.

## Dữ liệu có sẵn

| Thư mục | Nội dung | Số tin |
|---|---|---|
| `data/history/headcount_it_2026.csv.gz` | Tin IT đăng từ 04/2026 đến 19/10/2026, chủ yếu ở Mỹ; dùng làm dữ liệu xu hướng chính | 227.402, trong đó 55.617 có lương |
| `data/crawled/arbeitnow/` | Tin crawl từ Arbeitnow, chủ yếu ở châu Âu, không có lương | 4.357 (crawl ngày 20/12) |
| `data/crawled/remotive/` | Tin remote từ Remotive, có lương | 13 (API miễn phí chỉ trả bấy nhiêu) |
| `data/crawled/runs.csv` | Nhật ký các lần crawl | |

Mỗi file trong `data/crawled/<nguồn>/` là **một lần crawl**, đặt tên theo ngày. `build_db.py` gộp các lần crawl lại: tin thấy lần đầu ngày nào thì ghi vào `first_seen`, thấy lần cuối ngày nào thì ghi vào `last_seen`.

### Các bảng trong database

- `jobs`: tin đã crawl, đã chuẩn hóa. Lương quy về **VND/tháng**.
- `history_jobs`: dữ liệu lịch sử. Lương tính theo **USD/năm**.
- `skills` và `job_skills`: kỹ năng tách từ mô tả công việc.
- `crawl_runs`: lịch sử các lần crawl.

Cột `role` là nhóm nghề, giá trị `Khác` nghĩa là không phải việc IT. Các cột còn lại gồm `level` (cấp bậc), `region` (vùng), `posted_date` (ngày đăng).

## Cấu trúc

```
jobpulse/
  contract.py          định dạng chung của 1 tin, danh sách vùng, tỉ giá   (cả nhóm, chỉ sửa khi đồng ý)
  crawlers/base.py     BaseCrawler: robots.txt, nghỉ giữa request, thử lại, ghi file   (A)
  crawlers/*.py        mỗi trang một crawler                                (A + mỗi người 1 cái)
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

Arbeitnow chỉ giữ tin trong khoảng 7 ngày gần nhất, nên **phải crawl mỗi ngày** đến 26/12 mới có đủ 2 tuần để so.

## Chia việc

| Người | Phụ trách | Bài học |
|---|---|---|
| **A** | Crawler: `BaseCrawler`, crawler TopCV (`crawlers/topcv.py`, đã có hướng dẫn) và VietnamWorks, crawl hằng ngày | 04, 07, 08, 09 |
| **B** | Chuẩn hóa và database: sửa regex trong `normalize.py` khi thấy phân loại sai, `build_db.py`, các hàm CRUD | 05, 06, 11, 12 |
| **C** | Phân tích: `trends.py`, đếm kỹ năng tăng nhanh, biểu đồ, model dự đoán lương | 10, 13, 15 |
| **D** | Web Flask: Dashboard, Chi tiết nghề, Admin (lịch sử crawl, CRUD nguồn), ghép các phần | 02, 03, 13, 14 |

Ngoài phần chính, B, C, D **mỗi người viết thêm 1 crawler** kế thừa `BaseCrawler`.

## Lịch

| Ngày | Mốc phải xong |
|---|---|
| 20/12 | Repo chạy được, ai cũng chạy được `build_db.py` |
| 21/12 | Crawler TopCV chạy; bắt đầu crawl hằng ngày |
| 22/12 | Một lệnh chạy được cả luồng crawl → database |
| 23/12 | Dashboard hiển thị số liệu thật |
| 24/12 | Đủ tính năng: chi tiết nghề, admin, model lương |
| 25/12 | **Tối nay dừng thêm tính năng**, chỉ sửa lỗi |
| 26/12 | Crawl lần cuối, viết báo cáo, slide, tập demo |
| 27/12 | Báo cáo |

## Quy tắc làm việc

- **Mỗi người làm trên nhánh riêng, trong thư mục của mình.** Dặn Claude không sửa file của người khác.
- **Chỉ một người (A) commit dữ liệu trong `data/crawled/`**, để tránh xung đột. A chạy `run_daily.bat` mỗi sáng, hoặc đặt lịch trong Task Scheduler.
- **Ghép code lúc 21h mỗi tối** và chạy thử cả luồng.
- **Mỗi người phải giải thích được code mình nộp.**
- **Khi crawl:** tuân thủ robots.txt, nghỉ ít nhất 3 giây giữa các request. Nếu gặp 403 hoặc Cloudflare thì dừng, không tìm cách vượt qua. CareerViet cấm `/vi/jobs/*` nên nhóm không crawl trang này.

## Nguồn dữ liệu và giấy phép

- **Headcount Labs, Tech and Software Jobs** (https://huggingface.co/datasets/HeadcountLabs/tech-jobs), giấy phép ODbL 1.0. Phải ghi nguồn "Headcount Labs" trên web và trong báo cáo.
- **Arbeitnow Job Board API** (https://www.arbeitnow.com/blog/job-board-api): API miễn phí. Phải ghi nguồn và dẫn link về tin gốc.
- **Remotive API** (https://remotive.com/api-documentation): phải ghi nguồn và dẫn link về tin gốc, không đăng lại tin lên trang tuyển dụng khác, chỉ gọi vài lần mỗi ngày.

Mô tả công việc thuộc quyền của nhà tuyển dụng. Repo này chỉ dùng cho mục đích học tập, nên để ở chế độ **Private**. Web chỉ hiển thị số liệu tổng hợp và link về tin gốc, không đăng lại nguyên văn tin tuyển dụng.
