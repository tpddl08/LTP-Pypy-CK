# Quản lý chi tiêu cá nhân

Ứng dụng Streamlit quản lý thu chi, danh mục, ngân sách và biểu đồ. SQLite lưu dữ liệu tại `database.db`; không cần máy chủ database.

## Dữ liệu và CSV

- Giao dịch do người dùng nhập hoặc lấy từ sao kê CSV cá nhân.
- Số dư khả dụng trong tháng = tổng Thu - tổng Chi. Không nhập ngân sách riêng; giao dịch Thu tăng số dư, giao dịch Chi bị chặn nếu vượt tổng Thu.
- CSV sao lưu lưu các giao dịch và danh mục. Khi khôi phục, số dư được tính lại từ các giao dịch Thu/Chi.
- Nút **Xuất toàn bộ dữ liệu** tạo một CSV backup có giao dịch (gồm mã, ngày, loại, danh mục, số tiền, ghi chú, nguồn và thời điểm tạo), danh mục và số dư ngân sách chung theo tháng (`record_type=budget`, `category=So du chung`, `month`, `amount`).
- Nhập CSV backup đầy đủ sẽ thay thế toàn bộ dữ liệu hiện tại để khôi phục đúng bản sao. CSV giao dịch thường chỉ thêm giao dịch mới.

## Chạy trên Windows

```powershell
venv\Scripts\activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Ứng dụng tự tạo `database.db` nếu chưa có. Tệp database được `.gitignore` bỏ qua để tránh đẩy dữ liệu cá nhân lên Git.

## Lưu database trên server

Gắn một thư mục lưu trữ bền vững vào server, cấp quyền ghi cho ứng dụng và đặt `SQLITE_PATH` tới tệp trong thư mục đó:

```sh
export SQLITE_PATH=/var/lib/quan-ly-chi-tieu/database.db
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

Ứng dụng tự tạo thư mục cha và database nếu chưa có. Nếu server chỉ có ổ tạm, dữ liệu có thể mất khi triển khai lại. Dùng một instance cho mỗi tệp SQLite.

## Kiểm thử

```powershell
venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Chức năng

- Thêm, xem, tìm, lọc, sửa và xóa giao dịch.
- Nhập/xuất CSV; thống kê theo ngày, tháng và danh mục.
- Biểu đồ cơ cấu chi tiêu, xu hướng 12 tháng và tiến độ ngân sách.
