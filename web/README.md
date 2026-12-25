# Web JobPulse (D)

```bash
python build_db.py          # sau mỗi lần git pull
python viz/build_data.py    # số liệu cho trang Nguồn dữ liệu
python -m web.app           # http://127.0.0.1:5001
python -m unittest tests.test_web
```

| Trang | Lấy số liệu từ |
|---|---|
| Tổng quan `/`, API `/api/nghe-dang-len` | `trends.rising_roles`, `trends.role_timeseries` (C) |
| Nghề `/nghe`, `/nghe/<nghề>` | `skills_trend` (C), `web/queries.py` |
| Kỹ năng `/ky-nang` | `skills_trend.rising_skills`, `top_skills` (C) |
| Việt Nam `/viet-nam` | `vn_compare.compare_nov_dec` (C) |
| Lương `/luong` | `salary_model.evaluate`, `predict`, `top_words` (C) |
| Nguồn dữ liệu `/nguon-du-lieu` | nhúng nguyên `viz/index.html` (A) |
| Admin `/admin` | `crud.py` (B) |

## Đưa lên Vercel

Bản đang chạy: https://jobpulse-sandy.vercel.app (project `jobpulse`, deploy bằng CLI từ `web/dist/`, không nối Git).

```bash
python -m web.build_deploy  # tạo web/dist/, khoảng 29 MB
cd web/dist
npx vercel --prod --yes
```

`web/dist/` chỉ cần Flask: database đã bỏ mô tả công việc, model lương được tính sẵn, Admin chỉ cho xem.
Có dữ liệu mới thì chạy lại từ `build_db.py` rồi đưa lên lại.

## Hạn chế

- Thay đổi qua Admin mất khi chạy lại `build_db.py`. Admin chưa có đăng nhập nên chỉ mở ghi khi chạy ở máy.
- Bản Vercel không đoán lương cho tiêu đề tự nhập, vì pandas và scikit-learn quá nặng.
- Đường theo tuần chỉ vẽ khi dữ liệu đến từ một nguồn (VietnamWorks hoặc dữ liệu lịch sử).
