from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import requests
from sqlalchemy import text

from backend.app.database import engine

BASE_URL = "http://127.0.0.1:8000"
STUDENT_ID = "22000004"
SECTION_ID = "WEB-02"


def test_rollback_via_api() -> None:
    """
    Kiem thu transaction rollback nhieu bang qua API.
    1. Dem so ban ghi enrollments ban dau qua DB.
    2. Gui POST /demo/rollback-test voi event_type khong hop le.
    3. Nhan ve HTTP 400 vi pham check constraint.
    4. Kiem tra so ban ghi enrollments khong thay doi, ban ghi khong duoc tao.
    """
    with engine.connect() as connection:
        count_before = connection.execute(
            text("SELECT COUNT(*) FROM enrollments")
        ).scalar_one()

        exists_before = connection.execute(
            text(
                "SELECT 1 FROM enrollments "
                "WHERE student_id = :student_id AND class_section_id = :class_section_id"
            ),
            {"student_id": STUDENT_ID, "class_section_id": SECTION_ID},
        ).first()

    if exists_before:
        # Neu da ton tai, don dep truoc khi test
        with engine.begin() as connection:
            connection.execute(
                text(
                    "DELETE FROM enrollments "
                    "WHERE student_id = :student_id AND class_section_id = :class_section_id"
                ),
                {"student_id": STUDENT_ID, "class_section_id": SECTION_ID},
            )
        with engine.connect() as connection:
            count_before = connection.execute(
                text("SELECT COUNT(*) FROM enrollments")
            ).scalar_one()

    print(f"[1] So luong enrollments truoc khi goi API: {count_before}")

    # Goi endpoint demo voi event_type khong hop le
    payload = {
        "student_id": STUDENT_ID,
        "class_section_id": SECTION_ID,
        "event_type": "INVALID_EVENT_TYPE",
    }
    response = requests.post(
        f"{BASE_URL}/demo/rollback-test",
        json=payload,
        timeout=10,
    )

    print(f"[2] HTTP Status Code: {response.status_code}")
    print(f"[3] Response Body: {response.text}")

    assert response.status_code in (400, 500), (
        f"Ky vong status 400 hoac 500, nhan ve: {response.status_code}"
    )

    # Kiem tra lai so luong enrollments
    with engine.connect() as connection:
        count_after = connection.execute(
            text("SELECT COUNT(*) FROM enrollments")
        ).scalar_one()

        still_exists = connection.execute(
            text(
                "SELECT 1 FROM enrollments "
                "WHERE student_id = :student_id AND class_section_id = :class_section_id"
            ),
            {"student_id": STUDENT_ID, "class_section_id": SECTION_ID},
        ).first()

    print(f"[4] So luong enrollments sau khi loi: {count_after}")
    assert count_after == count_before, (
        f"Loi: So luong enrollments bi thay doi! Truoc: {count_before}, Sau: {count_after}"
    )
    assert still_exists is None, (
        "Loi: Ban ghi enrollment van ton tai du transaction da gap loi o event!"
    )

    print("===> XAC NHAN ROLLBACK THANH CONG: enrollments KHONG DUOC TANG!")


if __name__ == "__main__":
    test_rollback_via_api()
