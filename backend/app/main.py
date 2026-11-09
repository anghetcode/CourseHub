from __future__ import annotations

import logging
from . import schemas
from fastapi import FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from .database import engine
from .schemas import EnrollmentCreate

logger = logging.getLogger(__name__)

app = FastAPI(
    title="CourseHub API",
    version="0.4.0",
    description="API thuc hanh Buoi 4 - transaction, locking va hieu nang",
)

# Buoi 5: chi cho phep frontend local goi API qua trinh duyet.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "PATCH"],
    allow_headers=["Content-Type"],
)

@app.get("/")
def read_root() -> dict[str, str]:
    return {"message": "CourseHub API dang hoat dong"}
@app.get("/health")
def health_check() -> dict[str, str]:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.exception("Khong ket noi duoc co so du lieu")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Khong ket noi duoc co so du lieu",
) from exc
    return {"status": "ok", "database": "connected"}

@app.get("/courses")
def list_courses(
    q: str | None = Query(default=None, min_length=1),
) -> list[dict[str, object]]:
    sql = """
        SELECT code, name, credits
        FROM courses
    """
    parameters: dict[str, object] = {}
    if q is not None:
        keyword = q.strip().lower()
        if not keyword:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tu khoa tim kiem khong duoc rong",
            )
        sql += """
            WHERE LOWER(code) LIKE :keyword
            OR LOWER(name) LIKE :keyword
        """
        parameters["keyword"] = f"%{keyword}%"
    sql += " ORDER BY code"
    with engine.connect() as connection:
        rows = connection.execute(text(sql), parameters).mappings().all()
    return [dict(row) for row in rows]

@app.get("/courses/{course_code}")
def get_course(course_code: str) -> dict[str, object]:
    sql = """
        SELECT code, name, credits
        FROM courses
        WHERE code = :course_code
    """
    with engine.connect() as connection:
        row = connection.execute(
            text(sql),
            {"course_code": course_code.upper()},
        ).mappings().first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Khong tim thay hoc phan",
        )
    return dict(row)

@app.get("/sections")
def list_sections(
    available_only: bool = False,
) -> list[dict[str, object]]:
    sql = """
        SELECT class_id, course_code, capacity, enrolled, remaining
        FROM v_section_summary
    """
    if available_only:
        sql += " WHERE remaining > 0"
    sql += " ORDER BY class_id"
    with engine.connect() as connection:
        rows = connection.execute(text(sql)).mappings().all()
    return [dict(row) for row in rows]

@app.get("/students/{student_id}/enrollments")
def list_student_enrollments(student_id: str) -> list[dict[str, object]]:
    student_sql = "SELECT id FROM students WHERE id = :student_id"
    enrollment_sql = """
        SELECT e.student_id,
            s.name AS student_name,
            cs.id AS class_section_id,
            c.code AS course_code,
            c.name AS course_name,
            e.registered_at
        FROM enrollments AS e
        JOIN students AS s ON s.id = e.student_id
        JOIN class_sections AS cs ON cs.id = e.class_section_id
        JOIN courses AS c ON c.code = cs.course_code
        WHERE e.student_id = :student_id
        ORDER BY cs.id
    """
    with engine.connect() as connection:
        student = connection.execute(
            text(student_sql),
            {"student_id": student_id},
        ).first()
        if student is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Khong tim thay sinh vien",
            )
        rows = connection.execute(
            text(enrollment_sql),
            {"student_id": student_id},
        ).mappings().all()
    return [dict(row) for row in rows]

@app.post(
    "/enrollments",
    status_code=status.HTTP_201_CREATED,
)
def create_enrollment(payload: EnrollmentCreate) -> dict[str, str]:
    student_sql = "SELECT id FROM students WHERE id = :student_id"
    lock_section_sql = """
        SELECT id, capacity
        FROM class_sections
        WHERE id = :class_section_id
        FOR UPDATE
    """
    duplicate_sql = """
        SELECT 1
        FROM enrollments
        WHERE student_id = :student_id
          AND class_section_id = :class_section_id
    """
    count_sql = """
        SELECT COUNT(*)
        FROM enrollments
        WHERE class_section_id = :class_section_id
    """
    insert_sql = """
        INSERT INTO enrollments (student_id, class_section_id)
        VALUES (:student_id, :class_section_id)
    """
    event_sql = """
        INSERT INTO enrollment_events
            (student_id, class_section_id, event_type, source, dataset)
        VALUES
            (:student_id, :class_section_id, 'CREATED', 'api', 'demo')
    """
    parameters = {
        "student_id": payload.student_id,
        "class_section_id": payload.class_section_id,
    }
    try:
        with engine.begin() as connection:
            student = connection.execute(
                text(student_sql),
                {"student_id": payload.student_id},
            ).first()
            if student is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Khong tim thay sinh vien",
                )

            section = connection.execute(
                text(lock_section_sql),
                {"class_section_id": payload.class_section_id},
            ).mappings().first()
            if section is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Khong tim thay lop hoc phan",
                )

            duplicated = connection.execute(
                text(duplicate_sql), parameters
            ).first()
            if duplicated is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Sinh vien da dang ky lop nay",
                )

            enrolled = connection.execute(
                text(count_sql),
                {"class_section_id": payload.class_section_id},
            ).scalar_one()
            if int(enrolled) >= int(section["capacity"]):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Lop hoc phan da het cho",
                )

            connection.execute(text(insert_sql), parameters)
            connection.execute(text(event_sql), parameters)
    except IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Dang ky xung dot voi du lieu hien tai",
        ) from exc

    return {
        "message": "Dang ky thanh cong",
        "student_id": payload.student_id,
        "class_section_id": payload.class_section_id,
    }

@app.delete(
    "/enrollments/{student_id}/{class_section_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_enrollment(student_id: str, class_section_id: str) -> Response:
    lock_section_sql = """
        SELECT id
        FROM class_sections
        WHERE id = :class_section_id
        FOR UPDATE
    """
    delete_sql = """
        DELETE FROM enrollments
        WHERE student_id = :student_id
          AND class_section_id = :class_section_id
        RETURNING student_id
    """
    event_sql = """
        INSERT INTO enrollment_events
            (student_id, class_section_id, event_type, source, dataset)
        VALUES
            (:student_id, :class_section_id, 'CANCELLED', 'api', 'demo')
    """
    parameters = {
        "student_id": student_id,
        "class_section_id": class_section_id,
    }

    with engine.begin() as connection:
        section = connection.execute(
            text(lock_section_sql),
            {"class_section_id": class_section_id},
        ).first()
        if section is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Khong tim thay lop hoc phan",
            )

        deleted = connection.execute(
            text(delete_sql), parameters
        ).first()
        if deleted is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Khong tim thay dang ky can huy",
            )

        connection.execute(text(event_sql), parameters)

    return Response(status_code=status.HTTP_204_NO_CONTENT)

from sqlalchemy import text # Đảm bảo đã import text ở đầu file

@app.get("/lecturers", response_model=list[schemas.Lecturer])
def get_lecturers():
    sql = """
        SELECT id, name
        FROM lecturers
        ORDER BY id;
    """
    with engine.connect() as connection:
        # Dùng .all() vì chúng ta lấy danh sách nhiều giảng viên
        rows = connection.execute(text(sql)).mappings().all()
        
    # Chuyển đổi kết quả thành danh sách các dictionary
    return [dict(row) for row in rows]

@app.get("/sections/{section_id}", response_model=schemas.SectionDetail)
def get_section_detail(section_id: str) -> dict[str, object]:
    sql = """
        SELECT 
            cs.id as section_id, 
            c.id as course_id, 
            c.name as course_name, 
            cs.semester_id, 
            l.name as lecturer_name, 
            cs.capacity, 
            COALESCE(v.enrolled, 0) as enrolled, 
            COALESCE(v.remaining, cs.capacity) as remaining
        FROM class_sections cs
        JOIN courses c ON cs.course_id = c.id
        JOIN lecturers l ON cs.lecturer_id = l.id
        LEFT JOIN v_section_summary v ON cs.id = v.section_id
        WHERE cs.id = :section_id
    """
    with engine.connect() as connection:
        row = connection.execute(
            text(sql),
            {"section_id": section_id.upper()}
        ).mappings().first()
        
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Khong tim thay lop hoc phan",
        )
    return dict(row)

@app.patch("/sections/{section_id}/capacity")
def update_section_capacity(section_id: str, data: schemas.CapacityUpdate) -> dict[str, object]:
    # Bước 1: Kiểm tra lớp học và lấy số lượng đã đăng ký
    check_sql = """
        SELECT cs.capacity, COALESCE(v.enrolled, 0) as enrolled
        FROM class_sections cs
        LEFT JOIN v_section_summary v ON cs.id = v.section_id
        WHERE cs.id = :section_id
    """
    with engine.connect() as connection:
        row = connection.execute(
            text(check_sql),
            {"section_id": section_id.upper()}
        ).mappings().first()
        
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Khong tim thay lop hoc phan",
            )
            
        enrolled = row["enrolled"]
        
        # Bước 2: Kiểm tra logic sức chứa mới
        if data.capacity < enrolled:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Suc chua khong duoc nho hon so sinh vien da dang ky",
            )
            
        # Bước 3: Cập nhật database
        update_sql = """
            UPDATE class_sections 
            SET capacity = :capacity 
            WHERE id = :section_id
        """
        connection.execute(
            text(update_sql),
            {"capacity": data.capacity, "section_id": section_id.upper()}
        )
        connection.commit()  # Bắt buộc phải có commit() khi dùng UPDATE/INSERT
        
    return {"message": "Cap nhat thanh cong", "new_capacity": data.capacity}

from fastapi import Query

@app.get("/courses")
def get_courses(
    q: str | None = None, 
    skip: int = Query(0, ge=0), 
    limit: int = Query(10, ge=1, le=100)
):
    with engine.connect() as connection:
        if q:
            # Tìm kiếm theo tên hoặc mã môn học
            sql = """
                SELECT * FROM courses 
                WHERE name ILIKE :q OR id ILIKE :q
                ORDER BY id 
                OFFSET :skip LIMIT :limit
            """
            rows = connection.execute(
                text(sql), 
                {"q": f"%{q}%", "skip": skip, "limit": limit}
            ).mappings().all()
        else:
            # Lấy tất cả có phân trang
            sql = """
                SELECT * FROM courses 
                ORDER BY id 
                OFFSET :skip LIMIT :limit
            """
            rows = connection.execute(
                text(sql), 
                {"skip": skip, "limit": limit}
            ).mappings().all()
            
    return [dict(row) for row in rows]


# ==============================================================================
# BUỔI 4: BÀI 1 & BÀI 2
# ==============================================================================

@app.get("/enrollment-events", response_model=list[schemas.EnrollmentEventOut])
def list_enrollment_events(
    student_id: str | None = Query(default=None, description="Mã sinh viên cần lọc"),
    event_type: str | None = Query(default=None, description="Loại sự kiện (CREATED, CANCELLED)"),
    skip: int = Query(default=0, ge=0, description="Số bản ghi bỏ qua"),
    limit: int = Query(default=20, ge=1, le=100, description="Số lượng bản ghi tối đa (1-100)"),
) -> list[dict[str, object]]:
    """
    Bài 1: Đọc lịch sử đăng ký (audit log).
    Hỗ trợ query parameter: student_id, event_type, skip, limit.
    Sắp xếp: occurred_at DESC, id DESC để đảm bảo thứ tự ổn định.
    Sử dụng bind parameter để bảo vệ khỏi SQL injection.
    Giới hạn limit từ 1 đến 100.
    """
    sql = """
        SELECT *
        FROM enrollment_events
        WHERE 1 = 1
    """
    actual_skip = skip if isinstance(skip, int) else 0
    actual_limit = limit if isinstance(limit, int) else 20
    parameters: dict[str, object] = {
        "skip": actual_skip,
        "limit": actual_limit,
    }

    if isinstance(student_id, str) and student_id.strip():
        sql += " AND student_id = :student_id"
        parameters["student_id"] = student_id.strip()

    if isinstance(event_type, str) and event_type.strip():
        sql += " AND event_type = :event_type"
        parameters["event_type"] = event_type.strip().upper()

    sql += " ORDER BY occurred_at DESC, id DESC OFFSET :skip LIMIT :limit"

    with engine.connect() as connection:
        rows = connection.execute(text(sql), parameters).mappings().all()

    return [dict(row) for row in rows]


@app.post("/demo/rollback-test", tags=["demo"])
def test_rollback_multi_table(payload: schemas.RollbackDemoRequest) -> dict[str, str]:
    """
    Bài 2: Kiểm thử rollback nhiều bảng trong môi trường thử nghiệm.
    Quy trình:
    1. INSERT vào bảng enrollments.
    2. Cố ý làm INSERT vào enrollment_events thất bại (ví dụ truyền event_type không hợp lệ
       như 'INVALID_EVENT_TYPE' vi phạm CHECK constraint ck_enrollment_events_type).
    3. Nhờ cơ chế transaction with engine.begin(), toàn bộ transaction bị rollback,
       xác nhận bản ghi trong bảng enrollments không được tăng.
    Lưu ý: Endpoint này phục vụ demo kiểm thử, giữ ngoài main production hoặc xóa sau bài.
    """
    insert_enrollment_sql = """
        INSERT INTO enrollments (student_id, class_section_id)
        VALUES (:student_id, :class_section_id)
    """
    insert_event_sql = """
        INSERT INTO enrollment_events
            (student_id, class_section_id, event_type, source, dataset)
        VALUES
            (:student_id, :class_section_id, :event_type, 'api', 'demo')
    """
    parameters = {
        "student_id": payload.student_id,
        "class_section_id": payload.class_section_id,
        "event_type": payload.event_type,
    }

    try:
        with engine.begin() as connection:
            # Bước 1: Thêm vào enrollments
            connection.execute(text(insert_enrollment_sql), parameters)
            # Bước 2: Cố ý làm thất bại khi thêm vào enrollment_events
            connection.execute(text(insert_event_sql), parameters)
    except IntegrityError as exc:
        logger.warning("Demo rollback triggered: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Rollback transaction thanh cong do loi rang buoc: {exc.orig}",
        ) from exc
    except Exception as exc:
        logger.warning("Demo rollback triggered: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Rollback transaction thanh cong: {str(exc)}",
        ) from exc

    return {"message": "Dang ky thanh cong (khong co loi xay ra)"}
