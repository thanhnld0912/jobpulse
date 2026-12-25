# Tiến độ JobPulse

Mỗi người tự cập nhật phần của mình khi xong một việc hoặc khi có điều cả nhóm cần biết. Ghi ngày, số liệu đo được và link PR.
Phần "Cần để ý" là các thay đổi của một người ảnh hưởng tới code của người khác: đọc trước khi bắt đầu việc mới.

Cập nhật lần cuối: 22/12/2026 (B).

## Tổng quan theo lịch

| Mốc | Việc | Ai | Trạng thái |
|---|---|---|---|
| 21/12 | Tỉ lệ `Khác` giảm rõ | B | Xong, PR #13 chờ gộp |
| 21/12 | Thêm 6 nguồn và tỉ giá SGD, SEK vào `contract.py` | B | PR #14 chờ cả nhóm duyệt |
| 23/12 | Hàm CRUD nguồn có test | B | Xong, PR #13 chờ gộp |
| 21/12 | Web chạy được, có link Vercel | D | Xong (25/12): https://jobpulse-sandy.vercel.app. Xem `web/README.md` |
| 23/12 | Nghề đang lên ở VN, tháng 11 so với tháng 12, kỹ năng tăng nhanh | C | (C cập nhật) |
| 23/12 | Dashboard có biểu đồ | D | Xong (25/12) |
| 24/12 | Trang Nguồn dữ liệu, model lương, Admin | A, C, D | (cập nhật) |

## B: làm sạch dữ liệu

### Đã xong (22/12)

**PR [#13](https://github.com/thanhnld0912/jobpulse/pull/13)** gồm `normalize.py`, `build_db.py`, `crud.py` và `tests/`:

1. **Xếp nghề.**
   - Thêm mẫu tiếng Việt và vài mẫu tiếng Đức, Thụy Điển. Thêm nhóm mới **BA/Product**, nên giờ có 11 nhóm cộng "Khác".
   - Tỉ lệ `Khác` toàn bộ giảm từ 43,6% xuống 35,0%. Riêng VietnamWorks giảm từ 52,8% xuống 37,5%.
   - **Đọc mô tả cho tin tiêu đề không rõ** (23/12): tin đang là `Khác` mà tiêu đề có chữ kỹ thuật (engineer, kỹ sư, chuyên viên, konsult…) thì đếm cụm từ trong 3.000 ký tự đầu của mô tả. Chỉ gán nghề khi nhóm đứng đầu có từ 4 lần khớp trở lên và gấp đôi nhóm đứng thứ hai. Thêm 304 tin có nghề, `Khác` giảm còn **33,0%**. Những tin này có `role_derived = 1`.
   - Soát tay 80 tin đoán từ mô tả (2 mẫu ngẫu nhiên): khoảng **70% đúng nhóm, 86% đúng là tin IT**. Lỗi chủ yếu ở kỹ sư phần cứng, cơ khí (validation, yield, CATIA). Độ chính xác này thấp hơn xếp theo tiêu đề, nên báo cáo ghi riêng.
2. **Đo độ chính xác trên mẫu gắn nhãn tay** gồm 235 tiêu đề, trong đó 80 tin VietnamWorks. Xem `tests/data/role_labels.csv`.

   | | Quy tắc cũ | Quy tắc mới |
   |---|---|---|
   | Xếp đúng nhóm | 73,6% | **85,5%** |
   | Bắt được tin IT (recall) | 72,9% | 92,3% |
   | Báo "là IT" mà đúng (precision) | 96,6% | 96,6% |

   Báo cáo dùng con số 85,5%. Sau khi sửa thêm theo lỗi thấy trong mẫu, con số đo lại là 92,3%, nhưng con số đó lạc quan vì đã chỉnh trên chính mẫu này.
3. **Đọc lương nước ngoài.**
   - Đọc được mã tiền ISO (SGD, CAD…), ký hiệu `S$`/`CA$`, lương theo giờ, ngày, tuần, năm.
   - Bỏ qua 401k, equity, bonus.
   - Tiền chưa có tỉ giá thì để trống, không đoán.
   - Trần 600k USD/năm, giống trần của dữ liệu lịch sử.
4. **Vùng.**
   - Thêm vùng **Châu Á**: 4.468 tin Singapore và châu Á trước đây nằm ở vùng "Khác".
   - JobTech ghi "Sverige" giờ được xếp vào Châu Âu.
5. **Tin trùng.**
   - Thêm cột `jobs.duplicate_of` và view **`jobs_unique`**.
   - 1.224 trên 17.472 tin (7%) là tin đăng lại hoặc trùng giữa các nguồn.
6. **CRUD nguồn.** Bảng `sources` và các hàm trong `jobpulse/crud.py`.
7. **Test.**
   - Chạy `python -m unittest`: 64 test thường, thêm 11 test property-based nếu máy có Hypothesis.
   - Test property-based cho phần đọc lương (cần Hypothesis, máy không có thì tự bỏ qua) đã tìm ra 2 lỗi làm `build_db.py` dừng giữa chừng. Cả hai đã sửa.

**PR [#14](https://github.com/thanhnld0912/jobpulse/pull/14)** chỉ sửa `contract.py`, **cần cả 4 người duyệt**:
- vùng mặc định cho 6 nguồn mới;
- thêm vùng `Châu Á` vào `REGIONS`;
- tỉ giá thật ngày 22/12 lấy từ Frankfurter, có hằng `RATES_DATE`. EUR cũ cao hơn thực tế 7%, GBP cao hơn 5%.
- Khi có PR này, tin MyCareersFuture mới đọc được lương. Số tin đọc được lương tăng từ 1.838 lên 6.419.

### Còn lại

- [ ] Nhóm duyệt và gộp #13, #14. Sau đó mọi người `git pull` rồi `python build_db.py`.
- [x] Đọc mô tả công việc cho tin có tiêu đề không khớp quy tắc nào (cột `role_derived`).
- [ ] Slide và chương báo cáo phần B: từ dữ liệu thô đến database, tỉ lệ `Khác` trước và sau, độ chính xác trên mẫu, tin trùng, sơ đồ bảng.

## Cần để ý khi triển khai

### Cả nhóm

- **Sau khi gộp #13 và #14:** `git pull`, rồi chạy lại `python build_db.py`. Nhóm nghề, vùng và lương của nhiều tin sẽ thay đổi, nên mọi con số đã chụp trước đó phải tính lại.
- **Đếm tin thì dùng `jobs_unique`, không dùng `jobs`.** View này có đủ cột như `jobs` nhưng đã bỏ tin trùng. Thường chỉ cần đổi tên bảng. Slide nhớ ghi "đếm theo tin không trùng".
- **Cột `role_derived`** (có ở `jobs`, `vn_baseline_nov`, `postings_desc`): bằng 1 nghĩa là nghề được đoán từ mô tả, độ chính xác khoảng 70%. Phân tích cần chắc chắn thì lọc `role_derived = 0`. Cột thêm vào giữa bảng, nên ai dùng `SELECT *` rồi lấy cột theo số thứ tự thì sửa sang lấy theo tên cột.
- **Danh sách nghề:** dùng `normalize.ROLE_NAMES` (12 tên, cuối là "Khác"). Không lấy từ `ROLES`, vì "AI/ML" có hai dòng mẫu.
- **Danh sách vùng:** dùng `contract.REGIONS`. Có vùng mới "Châu Á" sau khi gộp #14. Đừng viết cứng danh sách nghề hay vùng.
- **Lương:** cột `salary_*_vnd` là VND/tháng, tỉ giá chụp ngày `contract.RATES_DATE`. Báo cáo ghi rõ ngày này.
- **Thấy tin bị xếp nhầm nghề hoặc gộp nhầm là trùng:** gửi B id tin. Sửa `normalize.py` xong thì chạy `python -m tests.test_role_labels` để chắc độ chính xác không tụt.

### A: crawl và trang Nguồn dữ liệu

- **`source_stats.py` đang đếm trên `jobs`.**
  - `daily_posted` và word cloud nên chuyển sang `jobs_unique`. Nếu không, tin đăng lại của MyCareersFuture làm biểu đồ "số tin theo ngày" tăng ảo.
  - `summary` (mỗi nguồn crawl được bao nhiêu) giữ `jobs` cũng được, nhưng ghi rõ "kể cả tin trùng".
- **Bản đồ:** nút "Châu Á" trên `viz/index.html` giờ có dữ liệu (cột `region` = "Châu Á").
- **Tên nguồn và link để ghi nguồn** (giấy phép bắt buộc): lấy từ bảng `sources` (`label`, `url`) hoặc `crud.list_sources(con)`.
- **Thêm nguồn crawl mới** (README nói không thêm nữa, nhưng nếu có): thêm vào `crud.SOURCE_INFO` và `contract.SOURCE_DEFAULT_REGION`, không thì vùng mặc định của nguồn đó là "Khác".
- **Định dạng `salary_raw` khi viết crawler:** giữ mã tiền hoặc ký hiệu, ví dụ `"4000 - 6000 SGD/monthly"`. Chuỗi chỉ có `"20k"` mà không có đơn vị tiền sẽ bị hiểu là USD; mã tiền chưa có tỉ giá thì lương để trống.

### C: phân tích

- **`trends.py`:** thêm `"jobs_unique"` vào `TABLES` (cùng cột lương với `jobs`) rồi gọi `rising_roles(con, table="jobs_unique")`. Chạy thử: bỏ tin trùng làm thứ hạng thay đổi nhiều. IT Support/Network từ hạng 8 lên 1, Web/Full-stack từ hạng 7 lên 3.
- **Lương trung vị đang bỏ sót tin chỉ ghi một đầu.** `(min + max) / 2` ra NULL với các tin như "Tới 17tr", "Từ $700". Với VietnamWorks đây là **38 trên 183 tin có lương (21%)**. Nên dùng `COALESCE((min + max) / 2.0, min, max)`, hoặc ghi rõ hạn chế này trong báo cáo.
- **Nhóm BA/Product mới không có trong `history_jobs`** (dữ liệu lịch sử tính sẵn theo 10 nhóm cũ). So với dữ liệu lịch sử thì bỏ nhóm này ra, hoặc chạy lại `tools/make_history.py`.
- **Nhóm quá ít tin cho kết quả nhiễu:** bảng 3 ngày hiện tại có Mobile +231% nhưng chỉ dựa trên 11 tin. Nên kiểm tra lại ngưỡng `min_jobs`.
- **`vn_baseline_nov`** cũng xếp nghề bằng cùng hàm với `jobs` (kể cả đọc mô tả), nên khi rebuild thì nghề của tin tháng 11 cũng đổi theo quy tắc mới. Hai tháng vẫn so được với nhau, nhưng con số tháng 11 đã chụp trước đó sẽ khác.
- **Model lương:** sau khi gộp #14, khoảng 4.400 tin Singapore (SGD) có lương và chiếm phần lớn dữ liệu có lương. Nên đưa vùng hoặc nguồn vào làm đặc trưng, hoặc tách riêng tin Việt Nam, không thì model học lương Singapore. Báo MAE riêng cho tin Việt Nam.

### D: web

- **Trang Admin gọi `jobpulse/crud.py`:** `list_sources`, `get_source`, `create_source`, `update_source`, `delete_source`.
  - Lỗi dữ liệu báo bằng `crud.SourceError` (là `ValueError`), thông báo bằng tiếng Việt nên hiện thẳng cho người dùng được.
  - Nguồn còn tin thì phải truyền `delete_jobs=True` mới xoá được. Nên hỏi xác nhận trước, hoặc gợi ý `active=False` để chỉ tắt nguồn.
- **Hai hạn chế cần ghi trong phần "hạn chế":**
  - `build_db.py` tạo lại database từ đầu, nên thay đổi làm qua Admin mất sau lần build tiếp theo.
  - Trên Vercel, hệ thống file của hàm serverless chỉ đọc được (trừ `/tmp`), nên ghi vào SQLite sẽ lỗi. Admin nên demo ở máy, hoặc trên Vercel thì chỉ cho xem.
- **Bộ lọc:** nghề lấy từ `normalize.ROLE_NAMES`, vùng lấy từ `contract.REGIONS`. Dashboard đếm tin trên `jobs_unique`.
- **Ghi nguồn dữ liệu trên web** (giấy phép bắt buộc): lấy `label` và `url` từ bảng `sources`, cộng thêm "Headcount Labs" cho dữ liệu lịch sử.

## Cách chạy kiểm tra

```powershell
python build_db.py                    # tạo lại database
python -m unittest                    # toàn bộ test (test property-based tự bỏ qua nếu chưa cài hypothesis)
python -m tests.test_role_labels      # độ chính xác xếp nghề trên mẫu gắn nhãn, và các tin còn xếp sai
uv run --no-project --with-requirements requirements.txt --with hypothesis python -m unittest tests.test_salary_properties
```
