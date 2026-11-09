-- 13_business_index.sql
-- Bài 3: Chỉ mục thứ hai theo nghiệp vụ trên enrollment_events

-- Nghiệp vụ: Xem/thống kê dòng sự kiện đăng ký/hủy theo lớp học phần trong khoảng thời gian xác định
-- Truy vấn:
--   - Lọc chính xác theo class_section_id và event_type
--   - Lọc theo dải thời gian occurred_at
--   - Sắp xếp occurred_at DESC để lấy các sự kiện gần nhất (LIMIT 50)

-- 1. EXPLAIN TRƯỚC KHI TẠO INDEX THEO NGHIỆP VỤ
-- (Lúc này bảng chỉ có index mặc định trên dataset, student_id)
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, student_id, class_section_id, event_type, occurred_at
FROM enrollment_events
WHERE class_section_id = 'WEB-01'
  AND event_type = 'CREATED'
  AND occurred_at >= TIMESTAMP '2025-10-01 00:00:00'
  AND occurred_at < TIMESTAMP '2025-12-31 23:59:59'
ORDER BY occurred_at DESC
LIMIT 50;

-- 2. THIẾT KẾ VÀ TẠO COMPOSITE INDEX THEO THỨ TỰ CỘT TỐI ƯU
-- Nguyên tắc:
--   - Các cột lọc theo phép bằng (=) đặt trước: class_section_id, event_type
--   - Cột lọc dải (range >=, <) và sắp xếp đặt sau: occurred_at DESC
CREATE INDEX IF NOT EXISTS idx_enrollment_events_section_type_time
ON enrollment_events (class_section_id, event_type, occurred_at DESC);

-- Cập nhật thống kê bộ lập lịch
ANALYZE enrollment_events;

-- 3. EXPLAIN SAU KHI TẠO INDEX THEO NGHIỆP VỤ
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, student_id, class_section_id, event_type, occurred_at
FROM enrollment_events
WHERE class_section_id = 'WEB-01'
  AND event_type = 'CREATED'
  AND occurred_at >= TIMESTAMP '2025-10-01 00:00:00'
  AND occurred_at < TIMESTAMP '2025-12-31 23:59:59'
ORDER BY occurred_at DESC
LIMIT 50;

-- 4. GIẢI THÍCH THỨ TỰ CỘT VÀ TẠI SAO KHÔNG TẠO INDEX CHO MỌI CỘT:
-- - Thứ tự (class_section_id, event_type, occurred_at DESC):
--   + class_section_id có độ chọn lọc (cardinality) cao hơn, lọc bỏ phần lớn dữ liệu của các lớp khác.
--   + event_type thu hẹp chính xác loại sự kiện cần thống kê.
--   + occurred_at DESC giúp cây B-tree định vị đúng dải thời gian và đọc theo chiều giảm dần,
--     loại bỏ hoàn toàn thao tác Sort/Top-N Heapsort trong bộ nhớ.
-- - Không tạo index cho mọi cột:
--   + Mỗi index bổ sung sẽ làm chậm các thao tác ghi (INSERT / UPDATE / DELETE) do PostgreSQL
--     phải cập nhật lại từng cây chỉ mục (write penalty).
--   + Chiếm dụng thêm dung lượng đĩa và bộ nhớ RAM đệm (shared buffers), làm giảm hiệu năng chung.

