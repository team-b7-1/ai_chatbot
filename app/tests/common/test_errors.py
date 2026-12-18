"""공통 에러 형식 테스트: 예상 못 한 예외도 500 INTERNAL_ERROR로, CORS 헤더를 단 채 나간다."""
import os
import unittest

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-unit-tests-only-0123456789")

from fastapi.testclient import TestClient

from app.main import app


@app.get("/api/__test/boom")
def _boom():
    raise RuntimeError("테스트용 예외")


class InternalErrorTest(unittest.TestCase):
    def setUp(self):
        # lifespan(DB·seed)은 이 테스트에 필요 없어서 with 없이 만든다
        self.client = TestClient(app, raise_server_exceptions=False)

    def test_unexpected_error_uses_common_format(self):
        res = self.client.get("/api/__test/boom")
        self.assertEqual(res.status_code, 500)
        body = res.json()
        self.assertEqual(body["code"], "INTERNAL_ERROR")
        self.assertIn("message", body)
        self.assertIn("request_id", body)
        self.assertNotIn("테스트용 예외", body["message"])  # 내부 내용은 응답에 안 나간다

    def test_unexpected_error_keeps_cors_header(self):
        res = self.client.get("/api/__test/boom", headers={"Origin": "https://cm71.unbrdn.me"})
        self.assertEqual(res.status_code, 500)
        self.assertEqual(res.headers.get("access-control-allow-origin"), "https://cm71.unbrdn.me")

    def test_health_still_ok(self):
        self.assertEqual(self.client.get("/api/health").status_code, 200)


if __name__ == "__main__":
    unittest.main()
