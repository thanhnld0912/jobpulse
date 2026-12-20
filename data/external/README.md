# Dữ liệu ngoài (không có trên GitHub)

Hai file này không được đưa lên GitHub. Tải từ Drive của nhóm, đặt vào thư mục này với **đúng tên dưới đây**, rồi chạy `python build_db.py`.

| Tên file | Bảng trong database | Nội dung | Nguồn |
|---|---|---|---|
| `vietnam_jobs_2026-11.csv` | `vn_baseline_nov` | 1.051 tin Việt Nam (TopCV, VietnamWorks, ITviec, CareerViet, Saramin), crawl 19–20/11/2026 | Repo [LinhLaSieuSao/Data_Mining_Engineer](https://github.com/LinhLaSieuSao/Data_Mining_Engineer); không rõ giấy phép, phải ghi nguồn |
| `postings_with_description_2026-10.parquet` | `postings_desc` | 10.000 tin có lương và mô tả đầy đủ, đăng 09/09–09/10/2026, chủ yếu Mỹ | [minmaxxxer/job-postings-with-salaries-2026-10](https://huggingface.co/datasets/minmaxxxer/job-postings-with-salaries-2026-10); chỉ dùng cho học tập, không đăng lại tin |

Thiếu file nào thì `build_db.py` bỏ qua bảng tương ứng, các phần khác vẫn chạy bình thường.

## Lưu ý khi dùng

- **`vn_baseline_nov` là mốc tháng 11.** Bộ này chỉ được thu thập bằng 5 từ khóa: Data Analyst, AI Engineer, Data Engineer, Database Administrator, Data Scientist. Khi so với dữ liệu tháng 12, chỉ so trong các nghề này và chỉ trên tin crawl bằng cùng từ khóa. Có khoảng 45% tin không phải việc IT (`role = 'Khác'`), cần lọc ra.
- **Cột `*_derived = 1`** nghĩa là giá trị do nhóm suy ra, không có sẵn trong tin:
  - ngày đăng suy từ kiểu "Đăng 2 tuần trước";
  - cấp bậc suy từ số năm kinh nghiệm.

  Báo cáo phải nêu rõ những giá trị này là ước lượng.
- **Lương** quy về VND/tháng theo tỉ giá trong `jobpulse/contract.py`. Để trống nghĩa là tin ghi "Thỏa thuận" hoặc không ghi lương.
