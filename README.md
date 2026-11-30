# FoodRescue AI

**Trợ lý giảm lãng phí thực phẩm cho quán ăn và căn tin** (đồ án AI Agent Design 2026).

## Chạy tại máy (Windows / macOS / Linux)

Yêu cầu: Python **3.9+**. Không cần `pip install` vì ứng dụng dùng các thư viện chuẩn Python.

```bash
python server.py
```

Truy cập **http://localhost:8080** trên máy đang chạy. Windows có thể nhấp đúp `start_windows.bat`.

## Tính năng

- Dashboard thống kê lô thực phẩm, cảnh báo gần hạn và quá hạn.
- Quản lý kho: thêm, xóa, tìm kiếm, lọc lô.
- AI Agent prototype: phân tích theo quy tắc thời gian sử dụng; giải thích đề xuất.
- Quản lý duyệt/từ chối đề xuất; lưu lịch sử bằng SQLite.
- Xuất CSV tồn kho và lịch sử.
- Có năm lô demo được tạo lúc khởi chạy lần đầu.

## Tech stack

- **Backend:** Python `http.server` + SQLite; chỉ nghe `127.0.0.1:8080`.
- **Frontend:** HTML/CSS/JavaScript thuần trong `web/index.html`.
- **Database:** tự tạo tại `data/foodrescue.sqlite3` và được `.gitignore` loại trừ khỏi Git.

## API

| Method | Endpoint | Ý nghĩa |
| --- | --- | --- |
| GET | `/api/health` | Trạng thái server |
| GET | `/api/state` | Tồn kho, đề xuất, lịch sử |
| POST | `/api/items` | Tạo lô thực phẩm |
| DELETE | `/api/items/{id}` | Xóa lô |
| POST | `/api/analyze` | Tạo đề xuất theo quy tắc |
| POST | `/api/proposals/{id}/review` | Duyệt hoặc từ chối (`decision`) |
| GET | `/api/export/inventory` | Xuất kho CSV |
| GET | `/api/export/history` | Xuất lịch sử CSV |
| POST | `/api/reset` | Reset dữ liệu demo (cẩn trọng) |

## Chạy kiểm thử

```bash
python -m unittest discover -s tests -v
```

## Giới hạn và an toàn

Đây là **prototype phục vụ học tập**, chưa kết nối mô hình machine learning, các nguồn dữ liệu thực hoặc hệ thống giao dịch. Agent thực hiện quy tắc thời gian theo dữ liệu khai báo chứ **không kết luận thực phẩm an toàn**. Mọi đề xuất bán/ưu đãi chỉ được thực hiện khi nhân viên kiểm tra điều kiện an toàn thực phẩm.

Ứng dụng **không có đăng nhập/xác thực** và có API reset dữ liệu, nên chỉ sử dụng trên localhost, không mở cổng công khai lên Internet.

## Thành viên nhóm

Trần Thị Yến Nhi, Đặng Thị Mỹ Duyên, Huỳnh Trần Ngọc Trang, Trương Thị Kiều Diễm, Mai Thị Lành, Nguyễn Hữu Phú.
