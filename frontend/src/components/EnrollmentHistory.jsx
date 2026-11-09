import { useEffect, useState } from "react";
import { api } from "../api.js";

export default function EnrollmentHistory({ studentId, refresh }) {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(0);
  const pageSize = 5;

  useEffect(() => {
    let active = true;
    async function fetchEvents() {
      if (!studentId) return;
      setLoading(true);
      try {
        const data = await api(
          `/enrollment-events?student_id=${encodeURIComponent(
            studentId,
          )}&skip=${page * pageSize}&limit=${pageSize}`,
        );
        if (active) {
          // Chỉ lấy sự kiện (thường là demo hoặc tổng hợp của sinh viên)
          setEvents(data || []);
        }
      } catch (err) {
        if (active) setEvents([]);
      } finally {
        if (active) setLoading(false);
      }
    }
    fetchEvents();
    return () => {
      active = false;
    };
  }, [studentId, page, refresh]);

  return (
    <section className="panel">
      <h2>4. Nhật ký sự kiện của sinh viên (Audit Log)</h2>
      <p className="muted">
        Lịch sử đăng ký và hủy của sinh viên <strong>{studentId}</strong> (phân trang {pageSize} bản ghi/trang).
      </p>

      {loading && <p>Đang tải lịch sử sự kiện...</p>}

      {!loading && events.length === 0 && (
        <p>Chưa có sự kiện ghi nhận nào cho sinh viên này.</p>
      )}

      {!loading && events.length > 0 && (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Mã sự kiện</th>
                <th>Lớp học phần</th>
                <th>Hành động</th>
                <th>Thời gian</th>
                <th>Ghi chú</th>
              </tr>
            </thead>
            <tbody>
              {events.map((ev) => (
                <tr key={ev.id}>
                  <td>#{ev.id}</td>
                  <td><strong>{ev.class_section_id}</strong></td>
                  <td>
                    <span
                      className={
                        ev.event_type === "CREATED" ? "badge" : "badge full"
                      }
                    >
                      {ev.event_type === "CREATED" ? "Đăng ký" : "Hủy đăng ký"}
                    </span>
                  </td>
                  <td>{new Date(ev.occurred_at).toLocaleString("vi-VN")}</td>
                  <td>{ev.note || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <div style={{ marginTop: "12px", display: "flex", gap: "8px", alignItems: "center" }}>
            <button
              type="button"
              className="secondary"
              disabled={page === 0 || loading}
              onClick={() => setPage((p) => Math.max(0, p - 1))}
            >
              ← Trang trước
            </button>
            <span style={{ fontSize: "13px" }}>Trang {page + 1}</span>
            <button
              type="button"
              className="secondary"
              disabled={events.length < pageSize || loading}
              onClick={() => setPage((p) => p + 1)}
            >
              Trang sau →
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
