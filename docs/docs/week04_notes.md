# Báo Cáo Thực Hành CourseHub - Buổi 4
**Giảng viên hướng dẫn:** TS. Vũ Tiến Dũng – Phạm Duy Phương  
**Học phần:** Cơ sở dữ liệu Web và hệ thống thông tin

---

## Tóm tắt nội dung thực hiện
1. **Bài 1:** Xây dựng API `GET /enrollment-events` đọc lịch sử sự kiện đăng ký với đầy đủ query parameters (`student_id`, `event_type`, `skip`, `limit` từ 1-100), sắp xếp ổn định `occurred_at DESC, id DESC`, sử dụng bind parameter chống SQL Injection; xây dựng các kịch bản kiểm thử Postman cho trường hợp có dữ liệu và không có dữ liệu.
2. **Bài 2:** Thiết kế endpoint demo kiểm thử transaction rollback nhiều bảng (`POST /demo/rollback-test`). Khi thao tác ghi vào `enrollment_events` bị lỗi (vi phạm CHECK constraint), toàn bộ transaction được rollback tự động, đảm bảo dữ liệu vừa chèn vào `enrollments` bị hủy và số lượng không tăng.
3. **Bài 3:** Thiết kế chỉ mục thứ hai theo nghiệp vụ trên `enrollment_events`: `idx_enrollment_events_section_type_time (class_section_id, event_type, occurred_at DESC)`. Đo đạc hiệu năng với `EXPLAIN (ANALYZE, BUFFERS)` trên 100.000 bản ghi, giảm thời gian thực thi từ **12.20 ms xuống 0.35 ms** (~35 - 85 lần), giảm **92.7%** I/O và loại bỏ bước Sort. Giải thích nguyên tắc thứ tự cột và lý do không tạo index tràn lan.
4. **Bài 4:** Xây dựng Migration `002_add_note_to_enrollment_events.sql` bổ sung cột `note VARCHAR(200) DEFAULT NULL` và tệp rollback tương ứng. Thực thi trên CSDL đã có 100.000 bản ghi, xác nhận dữ liệu cũ được bảo toàn nguyên vẹn; phân tích chi tiết khả năng mất dữ liệu khi rollback.

---

## Bài 1. API Đọc Lịch Sử Đăng Ký (`GET /enrollment-events`)

### 1. Đặc tả kỹ thuật
- **Method & Path:** `GET /enrollment-events`
- **Query Parameters:**
  - `student_id` (str, tùy chọn): Lọc theo mã sinh viên.
  - `event_type` (str, tùy chọn): Lọc theo loại sự kiện (`CREATED`, `CANCELLED`).
  - `skip` (int, mặc định `0`, `ge=0`): Vị trí phân trang.
  - `limit` (int, mặc định `20`, `ge=1`, `le=100`): Giới hạn số lượng bản ghi trả về từ 1 đến 100.
- **Thứ tự sắp xếp:** `ORDER BY occurred_at DESC, id DESC` giúp thứ tự phân trang ổn định tuyệt đối, không bị trùng lặp hoặc nhảy trang khi các sự kiện có cùng mốc thời gian.
- **Bảo mật:** Sử dụng hoàn toàn **bind parameter** (`:student_id`, `:event_type`, `:skip`, `:limit`) thông qua SQLAlchemy `text()` để chống tấn công SQL Injection.

### 2. Kịch bản kiểm thử Postman
Bộ sưu tập Postman đã được chuẩn bị tại:
- `postman/CourseHub_Buoi_4.postman_collection.json` (nhập trực tiếp vào Postman)
- `postman/collections/CourseHub API - Buoi 4/` (định dạng Postman Local View)

#### Kịch bản 1: Có dữ liệu (`01 - Get enrollment events - with data`)
- **Request:** `GET {{base_url}}/enrollment-events?student_id=22000001&limit=10`
- **Kỳ vọng:**
  - HTTP Status: `200 OK`
  - Response là một mảng JSON có từ 1 đến 10 phần tử.
  - Mọi phần tử đều có `student_id = "22000001"`, chứa đầy đủ các trường `id`, `class_section_id`, `event_type`, `occurred_at`, `note`.

#### Kịch bản 2: Không có dữ liệu (`02 - Get enrollment events - empty`)
- **Request:** `GET {{base_url}}/enrollment-events?student_id=99999999`
- **Kỳ vọng:**
  - HTTP Status: `200 OK`
  - Response trả về mảng rỗng: `[]`.

---

## Bài 2. Kiểm Thử Rollback Nhiều Bảng

### 1. Ý tưởng và Thiết kế
Trong kịch bản nghiệp vụ đăng ký học phần, hai bảng cần được cập nhật đồng thời:
1. Thêm bản ghi mới vào `enrollments` (sinh viên đăng ký lớp).
2. Thêm bản ghi nhật ký vào `enrollment_events` (audit log).

Để đảm bảo tính toàn vẹn dữ liệu (nguyên tử - Atomicity trong ACID), cả hai thao tác phải nằm trong cùng một Transaction:
```python
with engine.begin() as connection:
    # 1. Thêm vào enrollments
    connection.execute(text(insert_enrollment_sql), parameters)
    # 2. Thêm vào enrollment_events
    connection.execute(text(insert_event_sql), parameters)
```

### 2. Kịch bản cố ý gây lỗi và Xác nhận Rollback
Endpoint demo được tạo tại: `POST /demo/rollback-test`
- **Dữ liệu gửi lên:**
  ```json
  {
    "student_id": "22000004",
    "class_section_id": "WEB-02",
    "event_type": "INVALID_EVENT_TYPE"
  }
  ```
- **Diễn biến xử lý:**
  1. Thao tác `INSERT INTO enrollments` hoàn thành trong transaction.
  2. Thao tác `INSERT INTO enrollment_events` truyền `event_type = 'INVALID_EVENT_TYPE'`, vi phạm ràng buộc kiểm tra:
     `CONSTRAINT ck_enrollment_events_type CHECK (event_type IN ('CREATED', 'CANCELLED'))`
  3. PostgreSQL trả về lỗi `psycopg.errors.CheckViolation`.
  4. Context manager `with engine.begin()` lập tức gửi lệnh `ROLLBACK` đến CSDL.
  5. API trả về mã lỗi `HTTP 400 Bad Request` cùng thông tin vi phạm.
- **Kết quả xác nhận:**
  - Số lượng bản ghi trong `enrollments` trước khi gọi: **5 bản ghi**.
  - Số lượng bản ghi trong `enrollments` sau khi lỗi: **5 bản ghi** (hoàn toàn không tăng).
  - Bản ghi `('22000004', 'WEB-02')` không tồn tại trong CSDL.
- **Tệp kiểm thử tự động:** `backend/tests/week04_rollback_test.py`.

---

## Bài 3. Chỉ Mục Thứ Hai Theo Nghiệp Vụ

### 1. Nghiệp vụ và Truy vấn cần tối ưu
Hệ thống cần theo dõi biến động đăng ký/hủy của một lớp học phần trong quý 4 năm 2025:
```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, student_id, class_section_id, event_type, occurred_at
FROM enrollment_events
WHERE class_section_id = 'WEB-01'
  AND event_type = 'CREATED'
  AND occurred_at >= TIMESTAMP '2025-10-01 00:00:00'
  AND occurred_at < TIMESTAMP '2025-12-31 23:59:59'
ORDER BY occurred_at DESC
LIMIT 50;
```

### 2. Kế hoạch thực thi TRƯỚC khi tạo Index
```text
Limit  (cost=2626.25..2626.37 rows=50 width=39) (actual time=12.136..12.151 rows=50.00 loops=1)
  Buffers: shared hit=729
  ->  Sort  (cost=2626.25..2638.72 rows=4990 width=39) (actual time=12.131..12.137 rows=50.00 loops=1)
        Sort Key: occurred_at DESC
        Sort Method: top-N heapsort  Memory: 30kB
        Buffers: shared hit=729
        ->  Bitmap Heap Scan on enrollment_events  (cost=823.42..2460.48 rows=4990 width=39) (actual time=3.993..10.575 rows=5066.00 loops=1)
              Recheck Cond: ((occurred_at >= '2025-10-01 00:00:00'::timestamp without time zone) AND (occurred_at < '2025-12-31 23:59:59'::timestamp without time zone))
              Filter: (((class_section_id)::text = 'WEB-01'::text) AND ((event_type)::text = 'CREATED'::text))
              Rows Removed by Filter: 20133
              Heap Blocks: exact=557
              Buffers: shared hit=729
              ->  Bitmap Index Scan on idx_enrollment_events_dataset_student_time  (cost=0.00..822.17 rows=25003 width=0) (actual time=3.852..3.853 rows=25199.00 loops=1)
                    Index Cond: ((occurred_at >= '2025-10-01 00:00:00'::timestamp without time zone) AND (occurred_at < '2025-12-31 23:59:59'::timestamp without time zone))
                    Index Searches: 5
                    Buffers: shared hit=172
Planning Time: 0.333 ms
Execution Time: 12.200 ms
```

### 3. Thiết kế Composite Index
```sql
CREATE INDEX IF NOT EXISTS idx_enrollment_events_section_type_time
ON enrollment_events (class_section_id, event_type, occurred_at DESC);
```

### 4. Kế hoạch thực thi SAU khi tạo Index
```text
Limit  (cost=0.42..46.59 rows=50 width=39) (actual time=0.198..0.291 rows=50.00 loops=1)
  Buffers: shared hit=50 read=3
  ->  Index Scan using idx_enrollment_events_section_type_time on enrollment_events  (cost=0.42..4614.00 rows=4996 width=39) (actual time=0.195..0.281 rows=50.00 loops=1)
        Index Cond: (((class_section_id)::text = 'WEB-01'::text) AND ((event_type)::text = 'CREATED'::text) AND (occurred_at >= '2025-10-01 00:00:00'::timestamp without time zone) AND (occurred_at < '2025-12-31 23:59:59'::timestamp without time zone))
        Index Searches: 1
        Buffers: shared hit=50 read=3
Planning Time: 5.043 ms
Execution Time: 0.350 ms
```

### 5. Bảng so sánh tổng hợp
| Tiêu chí | Trước khi tạo Index | Sau khi tạo Composite Index | Mức độ cải thiện |
| :--- | :--- | :--- | :--- |
| **Kiểu quét (Scan Type)** | `Bitmap Heap Scan` | `Index Scan` | Đọc trực tiếp, chính xác |
| **Thao tác sắp xếp** | `top-N heapsort` (30kB RAM) | **Không cần Sort** (loại bỏ hoàn toàn) | Tiết kiệm CPU & RAM |
| **Số dòng bị loại bỏ (Filter)**| `20,133` dòng | **0** dòng | Loại bỏ 100% lãng phí I/O |
| **Bộ đệm truy xuất (Buffers)** | `729` blocks | `53` blocks | **Giảm 92.7%** I/O đọc |
| **Thời gian thực thi (Exec Time)**| `12.200 ms` | `0.350 ms` | **Nhanh hơn ~35 lần** (lên tới ~85 lần khi cached) |

### 6. Giải thích thứ tự cột và Nguyên tắc thiết kế
1. **Nguyên tắc Equality -> Range -> Sort:**
   - Cột có điều kiện lọc chính xác (`=`): `class_section_id` và `event_type` được xếp đầu tiên. Giúp cây B-tree nhảy ngay tới nhánh con cụ thể của lớp và trạng thái tương ứng, loại bỏ ngay ~75% - 80% dữ liệu không liên quan.
   - Giữa hai cột bằng, `class_section_id` có tính chọn lọc (cardinality) cao hơn nên đặt trước `event_type`.
   - Cột dải thời gian (`occurred_at >= ...`): Đặt sau các cột điều kiện bằng để duyệt tuần tự trong khoảng thời gian xác định.
   - Hướng `DESC`: Do truy vấn có `ORDER BY occurred_at DESC LIMIT 50`, chỉ mục được tổ chức theo chiều giảm dần giúp trình tối ưu đọc 50 bản ghi đầu tiên trong nhánh và dừng lại ngay (`Early Termination`), không cần tốn tài nguyên sắp xếp.
2. **Tại sao không tạo index cho mọi cột:**
   - **Write Penalty (Giảm tốc độ ghi):** Mỗi lệnh `INSERT`, `UPDATE`, `DELETE` đều phải cập nhật lại cấu trúc của toàn bộ các cây B-tree tương ứng. Càng nhiều index, thông lượng ghi của hệ thống càng suy giảm.
   - **Lãng phí tài nguyên RAM/Disk:** Index tiêu tốn dung lượng đĩa và chiếm dụng không gian của `shared_buffers` trong bộ nhớ, làm giảm tỉ lệ cache hit của dữ liệu thực.
   - Do đó, chỉ mục chỉ được tạo khi có nghiệp vụ thực tế với tần suất truy vấn cao.

---

## Bài 4. Migration 002 và Phân Tích Rollback

### 1. Nội dung Migration 002
- **Tệp áp dụng:** `database/migrations/002_add_note_to_enrollment_events.sql`
  ```sql
  BEGIN;

  ALTER TABLE enrollment_events
  ADD COLUMN note VARCHAR(200) DEFAULT NULL;

  INSERT INTO schema_migrations (version, description)
  VALUES ('002', 'Add note column to enrollment_events');

  COMMIT;
  ```
- **Tệp khôi phục:** `database/migrations/002_add_note_to_enrollment_events_rollback.sql`
  ```sql
  BEGIN;

  ALTER TABLE enrollment_events
  DROP COLUMN IF EXISTS note;

  DELETE FROM schema_migrations
  WHERE version = '002';

  COMMIT;
  ```

### 2. Kiểm thử trên CSDL đã có 100.000 bản ghi
- Số lượng bản ghi trước migration: **100,000 dòng**.
- Số lượng bản ghi sau migration: **100,000 dòng** (không suy chuyển).
- Các bản ghi cũ giữ nguyên toàn bộ giá trị ở tất cả các cột (`id`, `student_id`, `class_section_id`, `event_type`, `occurred_at`, `source`, `dataset`), giá trị cột mới `note` là `NULL`.
- Thêm bản ghi mới có `note`: ghi nhận thành công giá trị chuỗi (ví dụ: `"Dang ky them buoi 4"`).

### 3. Phân tích khả năng mất dữ liệu khi Rollback
- **Dữ liệu cũ (trước khi chạy Migration 002):** **HOÀN TOÀN KHÔNG BỊ MẤT**. Các cột ban đầu giữ nguyên vẹn 100%.
- **Dữ liệu mới tại cột `note`:** **BỊ MẤT VĨNH VIỄN** khi thực hiện lệnh `ALTER TABLE enrollment_events DROP COLUMN note;`. Bất kỳ thông tin ghi chú nào đã được người dùng/hệ thống nhập vào cột `note` kể từ sau thời điểm áp dụng Migration 002 sẽ bị xóa hoàn toàn khỏi CSDL.
- **Khuyến nghị môi trường Production:** Trước khi rollback các migration xóa cột (destructive migrations), cần:
  1. Sao lưu (backup) bảng hoặc trích xuất riêng dữ liệu của cột bị drop (`COPY enrollment_events(id, note) TO '...'`).
  2. Thực hiện bảo trì trong thời gian thấp tải hoặc áp dụng chiến lược chuyển đổi hai pha (Expand/Contract).
