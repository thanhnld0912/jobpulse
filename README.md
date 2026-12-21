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

**Crawl tự động:** GitHub Actions (`.github/workflows/crawl.yml`) crawl khoảng 6:30 sáng mỗi ngày (lượt dự phòng 8:47, GitHub có thể chạy trễ) và tự commit vào `data/crawled/`. Muốn crawl ngay thì vào tab Actions, chọn "Crawl hằng ngày", bấm "Run workflow". GitHub crawl VietnamWorks và 8 nguồn nước ngoài: Arbeitnow, Remotive, Remote OK, Jobicy, Himalayas, JobTech (Thụy Điển), MyCareersFuture (Singapore), HN Who is hiring.

**Không crawl ITviec và TopCV:** cả hai trả lỗi 403 (chặn bot) khi thử ngày 20/12. Theo quy định, gặp 403 thì bỏ, không tìm cách vượt qua.

## Dữ liệu có sẵn

| Thư mục | Nội dung | Số tin |
|---|---|---|
| `data/history/headcount_it_2026.csv.gz` | Tin IT đăng từ 04/2026 đến 19/10/2026, chủ yếu ở Mỹ; dùng làm dữ liệu xu hướng chính | 227.402, trong đó 55.617 có lương |
| `data/crawled/arbeitnow/` | Tin crawl từ Arbeitnow, chủ yếu ở châu Âu, không có lương | 4.357 (crawl ngày 20/12) |
| `data/crawled/remotive/` | Tin remote từ Remotive, có lương | 13 (API miễn phí chỉ trả bấy nhiêu) |
| `data/crawled/remoteok/` | Tin remote từ Remote OK, nhiều tin tuyển người ở Mỹ, một phần có lương USD/năm | ~100 mỗi lần (API chỉ trả 100 tin mới nhất) |
| `data/crawled/jobicy/` | Tin remote ngành kỹ thuật từ Jobicy, ghi nước tuyển, một nửa có lương | ~290 (thử ngày 20/12) |
| `data/crawled/himalayas/` | Tin remote IT từ Himalayas (5 từ khóa), ghi nước tuyển, một phần có lương | ~1.000 (thử ngày 20/12) |
| `data/crawled/jobtech/` | Tin Data/IT ở Thụy Điển, API dữ liệu mở của cơ quan việc làm Thụy Điển, không có số lương | 1.000 mới nhất (thử ngày 20/12) |
| `data/crawled/mycareersfuture/` | Tin IT ở Singapore, cổng việc làm của chính phủ Singapore, gần như tin nào cũng có lương SGD/tháng | 1.000 mới nhất (thử ngày 20/12) |
| `data/crawled/hnhiring/` | Tin trong bài "Ask HN: Who is hiring?" 3 tháng gần nhất, phần lớn ở Mỹ, một phần có lương | ~700 (thử ngày 20/12) |
| `data/crawled/saramin/` | Tin IT ở Hàn Quốc từ Saramin, 5 từ khóa tiếng Hàn, 500 tin mới nhất mỗi từ khóa; có thẻ kỹ năng, ít tin ghi lương (đơn vị 만원 = 10.000 KRW) | 1.924 (thử ngày 20/12), **đã dừng**: từ 21/12 Saramin chặn kết nối |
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
  crawlers/*.py        mỗi trang một crawler: vietnamworks, saramin, 8 nguồn nước ngoài (A)
  normalize.py         regex tách lương, nhóm nghề, cấp bậc, vùng, kỹ năng (B)
  trends.py            điểm "đang lên"                                      (C)
  source_stats.py      số liệu về các nguồn crawl, trả về list/dict          (A)
viz/                   trang trực quan nguồn dữ liệu, mở index.html bằng trình duyệt (A)
docs/tong-quan.html    trang tổng quan dự án: luồng dữ liệu, ai làm gì, lịch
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

Mỗi người làm trên nhánh riêng, chỉ sửa file của mình, gộp vào `main` bằng pull request. Nguồn crawl đã chốt: VietnamWorks và 8 nguồn nước ngoài ở trên (Saramin đã dừng vì bị chặn). Không thêm nữa.

| | Phần | Việc (hạn) | File của mình |
|---|---|---|---|
| **A** | Dữ liệu | Theo dõi crawl mỗi sáng (đến 26/12) · Trang trực quan "Nguồn dữ liệu" `viz/index.html` theo bài Visualization: bản đồ, số tin theo ngày, cộng dồn, word cloud, mạng kỹ năng PageRank (khung đã có, 24/12 hoàn thiện) | `jobpulse/crawlers/`, `jobpulse/source_stats.py`, `viz/` |
| **B** | Database | Quy tắc tiếng Việt trong `normalize.py` để giảm nhóm `Khác` (21/12) · Đọc lương kiểu nước ngoài (USD/năm, USD/giờ, SGD/tháng) · Thêm 6 nguồn mới và tỉ giá SGD, SEK vào `contract.py`, báo nhóm trước (21/12) · Hàm thêm/sửa/xoá nguồn, có test (23/12) | `jobpulse/normalize.py`, `build_db.py`, `jobpulse/crud.py` |
| **C** | Phân tích | Nghề đang lên ở Việt Nam · Tháng 11 so với tháng 12 · Kỹ năng tăng nhanh (23/12) · Model lương có MAE (24/12) · Ghép báo cáo (26/12) | `jobpulse/trends.py`, `vn_compare.py`, `skills_trend.py`, `salary_model.py` |
| **D** | Web | Dựng web trong `web/`, đưa lên Vercel (21/12) · Biểu đồ, lọc theo vùng (23/12) · Gắn kết quả của C, trang của A, Admin dùng hàm của B (24/12) · Ghép slide (25/12) | `web/` |

Phối hợp: A và C viết hàm trả về list/dict, D chỉ gọi hàm và vẽ (D không viết SQL phân tích trong web). B viết hàm CRUD, D gọi từ trang Admin. B sửa `normalize.py` xong thì báo cả nhóm chạy lại `build_db.py`. Crawl lỗi hoặc thiếu dữ liệu thì báo A.

**Thuyết trình**, mỗi người thời gian bằng nhau, tự trả lời câu hỏi phần mình, làm slide và chương báo cáo phần mình:

| | Nội dung |
|---|---|
| A | Lấy dữ liệu từ đâu, robots.txt, vì sao bỏ ITviec, TopCV, CareerViet, LinkedIn, crawl tự động; trang "Nguồn dữ liệu" |
| B | Từ dữ liệu thô đến database: đổi ngày, đổi lương sang VND, tỉ lệ `Khác` trước và sau, sơ đồ bảng |
| C | Nghề đang lên, tháng 12 so với tháng 11, kỹ năng tăng nhanh, model lương sai bao nhiêu |
| D | Demo web, hạn chế, hướng phát triển |

## Lịch

| Ngày | Mốc phải xong |
|---|---|
| 20/12 | Crawl tự động chạy với VietnamWorks và 8 nguồn nước ngoài (xong; Saramin dừng từ 21/12 vì bị chặn) |
| 21/12 | B: tỉ lệ `Khác` giảm rõ. D: web chạy được và có link Vercel |
| 23/12 | B: hàm CRUD có test. C: có kết quả nghề đang lên ở Việt Nam, tháng 11 so với tháng 12, kỹ năng tăng nhanh. D: Dashboard có biểu đồ |
| 24/12 | Đủ tính năng: chi tiết nghề, Admin, trang Nguồn dữ liệu, model lương |
| 25/12 | **Tối nay dừng thêm tính năng**, chỉ sửa lỗi. Mỗi người nộp slide phần mình |
| 26/12 | Crawl lần cuối, ghép báo cáo và slide, tập thuyết trình cả nhóm ít nhất 1 lần |
| 27/12 | Báo cáo |

## Quy tắc làm việc

- **Mỗi người làm trên nhánh riêng, trong thư mục của mình.** Dặn Claude không sửa file của người khác.
- **Không ai tự commit `data/crawled/`.** GitHub Actions crawl mỗi sáng và tự commit. Mỗi sáng `git pull` rồi chạy lại `build_db.py`. Muốn thử crawler mới ở máy thì được, nhưng đừng commit file dữ liệu sinh ra.
- **Đặt tên nhánh và commit theo [Conventional Commits](https://www.conventionalcommits.org/), viết bằng tiếng Anh.**
  - Nhánh: `<loại>/<mô-tả-ngắn>`, ví dụ `feat/saramin-crawler`, `fix/role-rules`, `docs/report`.
  - Commit: `<loại>(<phạm vi>): <mô tả>`, viết thường, thể mệnh lệnh, không chấm cuối, ví dụ `feat(crawler): add Saramin crawler`, `fix(normalize): map "Kỹ sư dữ liệu" to Data Engineer`.
  - Loại: `feat` (tính năng mới), `fix` (sửa lỗi), `docs` (README, báo cáo), `refactor`, `test`, `ci` (GitHub Actions), `chore` (việc vặt, dữ liệu crawl).
  - Phạm vi thường dùng: `crawler`, `crawl`, `normalize`, `db`, `trends`, `web`, `readme`, `data`.
- **Ghép code lúc 21h mỗi tối** và chạy thử cả luồng.
- **Mỗi người phải giải thích được code mình nộp.**
- **Khi crawl:** tuân thủ robots.txt, nghỉ ít nhất 3 giây giữa các request. Nếu gặp 403 hoặc Cloudflare thì dừng, không tìm cách vượt qua. CareerViet cấm `/vi/jobs/*` nên nhóm không crawl trang này. TopCV chặn bằng Cloudflare và ITviec trả 403 (kiểm tra ngày 20/12) nên cũng không crawl. LinkedIn cấm mọi bot không được cho phép trong robots.txt và điều khoản sử dụng nên không crawl.

## Nguồn dữ liệu và giấy phép

- **Headcount Labs, Tech and Software Jobs** (https://huggingface.co/datasets/HeadcountLabs/tech-jobs), giấy phép ODbL 1.0. Phải ghi nguồn "Headcount Labs" trên web và trong báo cáo.
- **Arbeitnow Job Board API** (https://www.arbeitnow.com/blog/job-board-api): API miễn phí. Phải ghi nguồn và dẫn link về tin gốc.
- **Remotive API** (https://remotive.com/api-documentation): phải ghi nguồn và dẫn link về tin gốc, không đăng lại tin lên trang tuyển dụng khác, chỉ gọi vài lần mỗi ngày.
- **Remote OK API** (https://remoteok.com/api): phải dẫn link về tin trên Remote OK (link thường, không `nofollow`) và ghi tên Remote OK là nguồn. Không dùng logo Remote OK.
- **Jobicy API** (https://jobi.cy/apidocs): ghi rõ nguồn Jobicy kèm link, nút ứng tuyển dẫn về link tin gốc.
- **Himalayas API** (https://himalayas.app/api): ghi nguồn và dẫn link về tin gốc.
- **JobTech JobSearch API** (https://jobsearch.api.jobtechdev.se): dữ liệu mở của Arbetsförmedlingen (Thụy Điển), không cần khóa. Ghi nguồn "Arbetsförmedlingen / JobTech".
- **MyCareersFuture** (https://www.mycareersfuture.gov.sg): robots.txt cho phép mọi trang; dùng API JSON mà trang web gọi, 3 giây một request. Ghi nguồn và dẫn link về tin gốc.
- **Hacker News "Who is hiring?"** qua HN Algolia API (https://hn.algolia.com/api): ghi nguồn Hacker News và dẫn link về bình luận gốc.
- **Saramin** (https://www.saramin.co.kr): robots.txt cho phép trang tìm kiếm và trang tin; chỉ đọc trang tìm kiếm, nghỉ 3 giây giữa các request, tối đa 25 trang mỗi lần. Phải ghi nguồn và dẫn link về tin gốc. Từ 21/12 Saramin không cho kết nối (cả từ GitHub lẫn máy ở Việt Nam), theo quy định thì dừng, không lách. Code vẫn giữ trong `crawlers/saramin.py`.
- **VietnamWorks** (https://www.vietnamworks.com): dùng API tìm kiếm công khai mà trang web gọi, mỗi ngày một lần, nghỉ 3 giây giữa các request. Phải ghi nguồn và dẫn link về tin gốc.

Mô tả công việc thuộc quyền của nhà tuyển dụng. Repo này chỉ dùng cho mục đích học tập, nên để ở chế độ **Private**. Web chỉ hiển thị số liệu tổng hợp và link về tin gốc, không đăng lại nguyên văn tin tuyển dụng.
