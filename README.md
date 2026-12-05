# Quản lý chi tiêu cá nhân - Nhóm Pypy

Ứng dụng web Streamlit quản lý thu chi, danh mục, ngân sách và phân tích biểu đồ

## Nguồn và xử lý dữ liệu

- Giao dịch do người dùng nhập hoặc lấy từ sao kê CSV cá nhân; tên tệp nguồn được lưu cùng giao dịch.
- CSV cần các cột `date,type,category,amount`; `note` là tùy chọn. `type` nhận `Thu`/`Chi` hoặc `income`/`expense`.
- pandas chuẩn hóa, lọc và tổng hợp dữ liệu theo ngày, tháng, danh mục; Plotly vẽ biểu đồ.

## Chạy trên Terminal Windows

```powershell
python -m venv venv
venv\Scripts\activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Mặc định ứng dụng dùng `database.db` cạnh `app.py`. Tệp database đã có trong thư mục dự án và được `.gitignore` bỏ qua để tránh đẩy tài khoản, mật khẩu đã băm và giao dịch cá nhân lên Git.

## Triển khai lên server có ổ lưu trữ bền vững

Gắn một thư mục lưu trữ bền vững vào server, cấp quyền ghi cho tiến trình ứng dụng, rồi đặt `SQLITE_PATH` tới tệp trong thư mục đó trước khi khởi chạy:

```sh
export SQLITE_PATH=/var/lib/quan-ly-chi-tieu/database.db
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

Ứng dụng tự tạo thư mục cha và tệp database nếu chưa có. Hãy cấu hình ổ lưu trữ bền vững của nhà cung cấp để gắn vào `/var/lib/quan-ly-chi-tieu`; nếu nhà cung cấp chỉ cấp ổ tạm, dữ liệu có thể mất khi triển khai lại. Dùng một tiến trình/instance ứng dụng cho tệp SQLite này, không chia sẻ tệp cho nhiều instance chạy đồng thời.

Nếu triển khai bằng Git, `database.db` không được đẩy lên repo vì chứa dữ liệu thật.

## Tài khoản và bảo mật

- Đăng ký, đăng nhập và đăng xuất; phải đăng nhập mới xem và thao tác dữ liệu.
- Mật khẩu được băm bằng PBKDF2-HMAC-SHA256 với salt riêng, không lưu mật khẩu thô.
- Giao dịch, danh mục và ngân sách được truy vấn theo tài khoản đang đăng nhập.

## Kiểm thử

```powershell
venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Chức năng

- Thêm, xem, tìm, lọc, sửa và xóa giao dịch.
- Nhập/xuất CSV; thống kê theo ngày, tháng và danh mục.
- Biểu đồ cơ cấu chi tiêu và xu hướng 12 tháng.
- Lập ngân sách theo danh mục, theo dõi mức đã dùng và cảnh báo vượt hạn mức.
