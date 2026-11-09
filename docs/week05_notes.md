# Báo Cáo Thực Hành CourseHub - Buổi 5: Xây Dựng Frontend với React
**Giảng viên hướng dẫn:** TS. Vũ Tiến Dũng – Phạm Duy Phương  
**Học phần:** Cơ sở dữ liệu Web và hệ thống thông tin

---

## 1. Mục Tiêu & Cấu Trúc Dự Án Frontend
Buổi 5 kết nối giao diện Web (React + Vite) với hệ thống Backend FastAPI và CSDL PostgreSQL đã hoàn thiện ở Buổi 4:
- Tận dụng view `v_section_summary` để theo dõi sức chứa, số đã đăng ký và số chỗ còn lại.
- Gọi các endpoint `GET /courses`, `GET /sections`, `GET /students/{id}/enrollments`, `POST /enrollments` và `DELETE /enrollments/{id}/{class_id}`.
- Giữ nguyên cơ chế transaction và row-lock (`FOR UPDATE`) ở Backend.

### Cây thư mục Frontend:
```text
coursehub/
├── backend/                   # FastAPI + SQLAlchemy
├── database/                  # Schema, Seed, View, Migration, Scripts
│   └── 13_week05_verify.sql   # Truy vấn đối chiếu dữ liệu Buổi 5
├── docs/
│   └── week05_notes.md        # Tài liệu hướng dẫn và báo cáo
└── frontend/
    ├── package.json           # React 18.2.0, Vite 7.1.7
    ├── vite.config.js         # Cấu hình esbuild jsx: automatic
    ├── index.html             # Điểm gắn kết DOM id="root"
    ├── .env.example
    ├── .env.local             # VITE_API_BASE_URL=http://127.0.0.1:8000
    ├── tests/
    │   └── api.test.mjs       # Kiểm thử 8 tình huống của hàm api()
    └── src/
        ├── main.jsx           # Khởi tạo React root
        ├── App.jsx            # Điều phối state và logic toàn trang
        ├── api.js             # Hàm fetch dùng chung, xử lý 204, 404, 409, 422
        ├── styles.css         # CSS thuần responsive, Grid + Flexbox
        └── components/
            ├── Notice.jsx            # Thông báo trạng thái, lỗi, thành công
            ├── SectionTable.jsx      # Bảng danh sách lớp và nút Đăng ký
            ├── EnrollmentList.jsx    # Danh sách đăng ký và nút Hủy đăng ký
            ├── StudentForm.jsx       # Form chọn mã sinh viên (Bài 1)
            └── EnrollmentHistory.jsx # Nhật ký sự kiện có phân trang (Bài 3)
```

---

## 2. Cấu Hình CORS tại Backend
Để trình duyệt tại `http://localhost:5173` và `http://127.0.0.1:5173` được phép gọi API tại cổng `8000`:
```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "PATCH"],
    allow_headers=["Content-Type"],
)
```

---

## 3. Các Bài Tập Tự Thực Hành Đã Hoàn Thành

### Bài 1. Tách Form Chọn Sinh Viên Thành `StudentForm.jsx`
- Tạo component độc lập [`frontend/src/components/StudentForm.jsx`](file:///c:/Users/Lenovo/Downloads/CourseHub/frontend/src/components/StudentForm.jsx).
- Dùng props (`draftId`, `setDraftId`, `studentId`, `busy`, `loading`, `onSubmit`, `onRefresh`) truyền dữ liệu và hàm xử lý từ component cha `App.jsx`.
- Đảm bảo dữ liệu thống nhất, không tạo state bản sao gây lệch pha giao diện.

### Bài 2. Bổ Sung Bộ Lọc Học Phần
- Lấy danh sách mã học phần linh hoạt từ `GET /courses` (`INT2204`, `INT2205`, `INT2206`).
- Thêm dropdown `<select>` chọn học phần bên cạnh ô tìm kiếm và checkbox "Chỉ hiện lớp còn chỗ".
- Lọc tức thời trên client: Khi chọn một học phần không có lớp phù hợp, bảng hiển thị thông báo rỗng: *"Không có lớp phù hợp với bộ lọc."*

### Bài 3. Màn Hình Lịch Sử Sự Kiện Của Sinh Viên Có Phân Trang
- Tạo component [`frontend/src/components/EnrollmentHistory.jsx`](file:///c:/Users/Lenovo/Downloads/CourseHub/frontend/src/components/EnrollmentHistory.jsx).
- Gọi API `GET /enrollment-events?student_id=${studentId}&skip=${page*5}&limit=5` đã xây dựng ở Buổi 4.
- Hiển thị danh sách lịch sử (CREATED / CANCELLED, timestamp, note) với nút điều hướng "Trang trước" và "Trang sau", tải từng trang an toàn, không tải toàn bộ 100.000 dòng về trình duyệt.

### Bài 4. Mở Rộng Phân Trang Server-Side
- Đối với tập dữ liệu lớn trong thực tế, client không tải tất cả bản ghi về để dùng `filter()`. Thay vào đó, API cung cấp query params: `skip` ($\ge 0$), `limit` ($1 \le \text{limit} \le 100$), và sắp xếp ổn định `ORDER BY ... DESC, id DESC`.
- Client chỉ cần giữ `page` state và truyền tham số `skip = page * limit` vào request.

---

## 4. Kịch Bản Kiểm Thử & Đối Chiếu Dữ Liệu

### 1. Đăng ký lớp `WEB-01`
1. Nhập mã sinh viên `22000004` $\rightarrow$ Nhấn **Xem đăng ký**.
2. Tại hàng `WEB-01`, nhấn **Đăng ký** $\rightarrow$ Nhận phản hồi HTTP 201 Created.
3. Hàng `WEB-01` đổi trạng thái thành **Đã đăng ký**, số chỗ còn lại giảm về `0`.
4. Danh sách "3. Lớp đã đăng ký" hiển thị `WEB-01`.
5. Chạy truy vấn đối chiếu trong [`database/13_week05_verify.sql`](file:///c:/Users/Lenovo/Downloads/CourseHub/database/13_week05_verify.sql):
   - `enrollments` có cặp `('22000004', 'WEB-01')`.
   - `enrollment_events` có bản ghi `CREATED`.

### 2. Hủy đăng ký lớp `WEB-01`
1. Nhấn **Hủy đăng ký** tại mục 3 $\rightarrow$ Hộp thoại xác nhận xuất hiện $\rightarrow$ Chọn **OK**.
2. Gửi request `DELETE /enrollments/22000004/WEB-01` $\rightarrow$ Nhận HTTP 204 No Content.
3. Giao diện tự động tải lại dữ liệu mới nhất từ server: số chỗ còn lại của `WEB-01` trở lại `1`, nút đổi thành **Đăng ký**.
4. Chạy lại `13_week05_verify.sql`: Cặp đăng ký không còn trong `enrollments`; `enrollment_events` ghi nhận bản ghi `CANCELLED`.

### 3. Xử lý tranh chấp suất cuối (`RACE-01`)
- Mở hai tab trình duyệt cùng lúc (Tab A: sinh viên `22000002`, Tab B: sinh viên `22000004`).
- Cả hai tab thấy `RACE-01` còn 1 chỗ.
- Tab A nhấn Đăng ký thành công (HTTP 201).
- Tab B nhấn Đăng ký ngay sau đó mà không tải lại trang $\rightarrow$ Nhận thông báo lỗi: `HTTP 409: Lop hoc phan da het cho`.
- Tab B tự động tải lại dữ liệu và nút bấm chuyển thành **Hết chỗ** (disabled).
