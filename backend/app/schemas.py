from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field

class EnrollmentCreate(BaseModel):
    student_id: str = Field(
        min_length=8,
        max_length=8,
        examples=["22000004"],
    )
    class_section_id: str = Field(
        min_length=1,
        max_length=20,
        examples=["WEB-01"],
    )

# Dành cho Bài 1 Buổi 3
class Lecturer(BaseModel):
    id: str
    name: str

# Dành cho Bài 2 Buổi 3 (Chi tiết lớp học phần)
class SectionDetail(BaseModel):
    section_id: str
    course_id: str
    course_name: str
    semester_id: str
    lecturer_name: str
    capacity: int
    enrolled: int
    remaining: int

# Dành cho Bài 3 Buổi 3 (Cập nhật sức chứa)
class CapacityUpdate(BaseModel):
    capacity: int = Field(gt=0, description="Sức chứa phải là số nguyên lớn hơn 0")

# Dành cho Buổi 4 - Bài 1: Đọc lịch sử đăng ký
class EnrollmentEventOut(BaseModel):
    id: int
    student_id: str
    class_section_id: str
    event_type: str
    source: str
    dataset: str
    occurred_at: datetime
    note: Optional[str] = None

# Dành cho Buổi 4 - Bài 2: Demo rollback
class RollbackDemoRequest(BaseModel):
    student_id: str = Field(
        min_length=8,
        max_length=8,
        examples=["22000004"],
    )
    class_section_id: str = Field(
        min_length=1,
        max_length=20,
        examples=["WEB-02"],
    )
    event_type: str = Field(
        default="INVALID_EVENT_TYPE",
        description="Giá trị event_type cố ý vi phạm check constraint để kiểm thử rollback",
    )
