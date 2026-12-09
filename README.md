# Quản lý chi tiêu cá nhân

Ứng dụng Streamlit quản lý thu chi, danh mục, ngân sách và biểu đồ. SQLite lưu dữ liệu tại `database.db`; không cần máy chủ database.

## Dữ liệu và CSV

- Giao dịch do người dùng nhập hoặc lấy từ sao kê CSV cá nhân.
- Số dư khả dụng trong tháng = tổng Thu - tổng Chi. Không nhập ngân sách riêng; giao dịch Thu tăng số dư, giao dịch Chi bị chặn nếu vượt tổng Thu.
- CSV sao lưu lưu các giao dịch và danh mục. Khi khôi phục, số dư được tính lại từ các giao dịch Thu/Chi.
- Nút **Xuất toàn bộ dữ liệu** tạo một CSV backup có giao dịch (gồm mã, ngày, loại, danh mục, số tiền, ghi chú và thời điểm tạo) cùng danh mục.
- Nhập CSV backup đầy đủ sẽ thay thế toàn bộ dữ liệu hiện tại để khôi phục đúng bản sao. CSV giao dịch thường chỉ thêm giao dịch mới.

## Chạy trên Windows

```powershell
venv\Scripts\activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Ứng dụng tự tạo `database.db` trong thư mục dự án nếu chưa có. Dữ liệu được lưu qua các lần chạy ứng dụng; tệp database được `.gitignore` bỏ qua để tránh đẩy dữ liệu cá nhân lên Git. Khi cập nhật từ phiên bản cũ, ứng dụng sẽ chuyển dữ liệu đang có trong phiên Streamlit sang database này.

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
- Nhập nhanh nhiều giao dịch từ câu tiếng Việt, rà soát và xác nhận trước khi lưu.
- Ngân sách theo danh mục với cảnh báo khi đạt 80% và 100%; dự báo chi cuối tháng từ mức chi trung bình/ngày.
- Quy đổi chi tiêu sang giờ làm theo mức thu nhập giờ cấu hình trong phiên sử dụng.
- Cố vấn tài chính dựa trên dữ liệu thu chi: cảnh báo thâm hụt, hạn mức gần/vượt, tỷ trọng danh mục lớn và so sánh với tháng trước.
- Gắn nhãn sự kiện bằng cú pháp `[Tên sự kiện]` trong ghi chú; giao dịch gắn nhãn được liệt kê riêng.
- Xuất thêm Excel gồm các trang Giao dịch, Danh mục và Ngân sách.

### Giới hạn hiện tại

- Tải ảnh hóa đơn để xem được, nhưng OCR tự động chưa được tích hợp; có thể nhập từng khoản qua Chat-to-Log.
- Chat-to-Log hiện phân tích mẫu số tiền phổ biến (ví dụ `45k`, `1 triệu`) và gợi ý một số danh mục; cần rà soát trước khi xác nhận.
- Chat-to-Log nhận diện Thu/Chi dựa trên từ khóa phổ biến; luôn xem lại loại và danh mục trước khi xác nhận.
- Các ví, chuyển khoản nội bộ, giao dịch định kỳ, vay/nợ, hũ tiết kiệm và cây danh mục cha/con chưa được triển khai trong phiên bản này.
