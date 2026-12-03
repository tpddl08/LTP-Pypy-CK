# Quản lý chi tiêu cá nhân - Nhóm Pypy

Ứng dụng web Streamlit để ghi nhận thu chi, phân loại giao dịch, theo dõi ngân sách và xem xu hướng chi tiêu

## Nguồn và xử lý dữ liệu

- Dữ liệu thực tế do người dùng nhập hoặc nhập từ sao kê CSV cá nhân; ứng dụng lưu tên tệp nguồn cùng từng giao dịch. Không có dữ liệu mẫu giả định được đưa vào cơ sở dữ liệu.
- CSV cần các cột `date,type,category,amount`; `note` là tùy chọn. `type` nhận `Thu`/`Chi` hoặc `income`/`expense`. Tải CSV mẫu ngay trong tab **Dữ liệu**.
- pandas chuẩn hóa ngày, số tiền, loại giao dịch, loại dòng sai và tổng hợp theo tháng/ngày/danh mục. Plotly tạo biểu đồ cơ cấu, dòng tiền và xu hướng.

## Tài khoản và bảo mật
- Đăng ký bằng tên đăng nhập và mật khẩu tối thiểu 8 ký tự.
- Mật khẩu được băm bằng PBKDF2-HMAC-SHA256 với salt riêng; ứng dụng không lưu mật khẩu thô.
- Giao dịch, danh mục và ngân sách được truy vấn theo tài khoản đang đăng nhập.
- Khi chạy không database, tài khoản và dữ liệu chỉ nằm trong phiên Streamlit; PostgreSQL lưu dữ liệu lâu dài.

## Chạy trên Terminal Windows

```
python -m venv venv
venv\Scripts\activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Dữ liệu thử chỉ được giữ trong bộ nhớ của phiên Streamlit. CRUD, ngân sách, nhập CSV và biểu đồ hoạt động trong phiên đó; dữ liệu mất khi phiên kết thúc hoặc ứng dụng khởi động lại.

## Kiểm thử

Chạy các kiểm thử đơn vị bằng `unittest`

```
.\venv\Scripts\python -m unittest discover -s tests -v
```

## Chức năng

- Đăng ký, đăng nhập và đăng xuất; yêu cầu đăng nhập trước khi dùng các chức năng.

- Thêm, xem, tìm, lọc, sửa và xóa giao dịch; phân loại thu/chi.
- Nhập/xuất CSV, thống kê tháng, biểu đồ theo danh mục và ngày.
- Lập ngân sách theo tháng/danh mục, xem mức đã dùng và cảnh báo vượt hạn mức.
- So sánh xu hướng chi tiêu theo tháng trong 12 tháng gần nhất.

Ứng dụng chỉ kết nối cơ sở dữ liệu do người dùng cấu hình. Không gửi giao dịch đến API hoặc dịch vụ bên ngoài.
