import test from "node:test";
import assert from "node:assert/strict";

// Định nghĩa mock fetch toàn cục cho môi trường Node test
const originalFetch = globalThis.fetch;

test("api() - 1. GET trả về dữ liệu JSON thành công", async () => {
  globalThis.fetch = async () => ({
    ok: true,
    status: 200,
    text: async () => JSON.stringify([{ class_id: "WEB-01" }]),
  });

  const { api } = await import("../src/api.js?" + Date.now());
  const data = await api("/sections");
  assert.deepEqual(data, [{ class_id: "WEB-01" }]);
});

test("api() - 2. DELETE status 204 trả về null (không đọc body)", async () => {
  globalThis.fetch = async () => ({
    ok: true,
    status: 204,
  });

  const { api } = await import("../src/api.js?" + Date.now());
  const data = await api("/enrollments/22000004/WEB-01", { method: "DELETE" });
  assert.equal(data, null);
});

test("api() - 3. Trả về mã lỗi 404/409 với chuỗi detail", async () => {
  globalThis.fetch = async () => ({
    ok: false,
    status: 409,
    text: async () => JSON.stringify({ detail: "Lop hoc phan da het cho" }),
  });

  const { api } = await import("../src/api.js?" + Date.now());
  await assert.rejects(
    async () => {
      await api("/enrollments", {
        method: "POST",
        body: { student_id: "22000004", class_section_id: "RACE-01" },
      });
    },
    (err) => {
      assert.equal(err.status, 409);
      assert.match(err.message, /HTTP 409: Lop hoc phan da het cho/);
      return true;
    },
  );
});

test("api() - 4. Trả về mã lỗi 422 với detail dạng mảng", async () => {
  globalThis.fetch = async () => ({
    ok: false,
    status: 422,
    text: async () =>
      JSON.stringify({
        detail: [{ msg: "Mã sinh viên phải gồm 8 ký tự" }, { msg: "Lớp không hợp lệ" }],
      }),
  });

  const { api } = await import("../src/api.js?" + Date.now());
  await assert.rejects(
    async () => {
      await api("/enrollments", { method: "POST", body: {} });
    },
    (err) => {
      assert.equal(err.status, 422);
      assert.match(err.message, /Mã sinh viên phải gồm 8 ký tự; Lớp không hợp lệ/);
      return true;
    },
  );
});

test("api() - 5. Xử lý phản hồi không phải JSON hợp lệ", async () => {
  globalThis.fetch = async () => ({
    ok: true,
    status: 200,
    text: async () => "<html>Internal Server Error</html>",
  });

  const { api } = await import("../src/api.js?" + Date.now());
  await assert.rejects(
    async () => {
      await api("/some-bad-endpoint");
    },
    (err) => {
      assert.match(err.message, /phản hồi không phải JSON/);
      return true;
    },
  );
});

test("api() - 6. Ném lại AbortError khi bị hủy", async () => {
  globalThis.fetch = async () => {
    const err = new Error("The operation was aborted");
    err.name = "AbortError";
    throw err;
  };

  const { api } = await import("../src/api.js?" + Date.now());
  await assert.rejects(
    async () => {
      await api("/courses");
    },
    (err) => {
      assert.equal(err.name, "AbortError");
      return true;
    },
  );
});

test("api() - 7. Xử lý lỗi mất kết nối mạng hoặc CORS", async () => {
  globalThis.fetch = async () => {
    throw new TypeError("Failed to fetch");
  };

  const { api } = await import("../src/api.js?" + Date.now());
  await assert.rejects(
    async () => {
      await api("/sections");
    },
    (err) => {
      assert.match(err.message, /Không nhận được phản hồi API. Kiểm tra Backend\/CORS/);
      return true;
    },
  );
});

test("api() - 8. POST gửi Content-Type application/json và body chuẩn hóa", async () => {
  let capturedHeaders;
  let capturedBody;

  globalThis.fetch = async (url, options) => {
    capturedHeaders = options.headers;
    capturedBody = options.body;
    return {
      ok: true,
      status: 201,
      text: async () => JSON.stringify({ message: "Dang ky thanh cong" }),
    };
  };

  const { api } = await import("../src/api.js?" + Date.now());
  const res = await api("/enrollments", {
    method: "POST",
    body: { student_id: "22000004", class_section_id: "WEB-01" },
  });

  assert.equal(capturedHeaders["Content-Type"], "application/json");
  assert.equal(
    capturedBody,
    JSON.stringify({ student_id: "22000004", class_section_id: "WEB-01" }),
  );
  assert.equal(res.message, "Dang ky thanh cong");

  // Restore
  globalThis.fetch = originalFetch;
});
