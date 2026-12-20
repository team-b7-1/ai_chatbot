"""request_id 미들웨어 테스트: 모든 응답 헤더에 X-Request-ID가 있고, 에러 본문의 request_id와 같다."""
import os
import unittest

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-unit-tests-only-0123456789")

from fastapi.testclient import TestClient

from app.main import app


@app.get("/api/__test/request-id-boom")
def _boom():
    raise RuntimeError("테스트용 예외")


class RequestIdTest(unittest.TestCase):
    def setUp(self):
        # lifespan(DB·seed)은 이 테스트에 필요 없어서 with 없이 만든다
        self.client = TestClient(app, raise_server_exceptions=False)

    def test_success_response_has_header(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.headers.get("X-Request-ID"))

    def test_each_request_gets_new_id(self):
        first = self.client.get("/api/health").headers["X-Request-ID"]
        second = self.client.get("/api/health").headers["X-Request-ID"]
        self.assertNotEqual(first, second)

    def test_error_body_matches_header(self):
        # 토큰 없이 me → 401 UNAUTHORIZED
        res = self.client.get("/api/auth/me")
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["request_id"], res.headers["X-Request-ID"])

    def test_validation_error_matches_header(self):
        res = self.client.post("/api/auth/login", json={})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["request_id"], res.headers["X-Request-ID"])

    def test_500_has_header_and_matching_body(self):
        res = self.client.get("/api/__test/request-id-boom")
        self.assertEqual(res.status_code, 500)
        self.assertEqual(res.json()["request_id"], res.headers["X-Request-ID"])

    def test_browser_can_read_header(self):
        res = self.client.get("/api/health", headers={"Origin": "https://cm71.unbrdn.me"})
        self.assertEqual(res.headers.get("access-control-allow-origin"), "https://cm71.unbrdn.me")
        self.assertIn("x-request-id", res.headers.get("access-control-expose-headers", "").lower())


if __name__ == "__main__":
    unittest.main()