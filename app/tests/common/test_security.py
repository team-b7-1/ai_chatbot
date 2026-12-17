"""비밀번호 해시 테스트: 결과가 맞고, 동시에 계산하는 수가 설정값을 넘지 않는다."""
import os
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-unit-tests-only-0123456789")

from app import security
from app.config import PASSWORD_HASH_CONCURRENCY


class PasswordHashTest(unittest.TestCase):
    def test_hash_and_verify(self):
        hashed = security.hash_password("correct-password")
        self.assertNotEqual(hashed, "correct-password")
        self.assertTrue(security.verify_password("correct-password", hashed))
        self.assertFalse(security.verify_password("wrong-password", hashed))

    def test_concurrent_hashing_is_limited(self):
        running = 0
        peak = 0
        lock = threading.Lock()

        def slow_hash(_password):
            nonlocal running, peak
            with lock:
                running += 1
                peak = max(peak, running)
            time.sleep(0.05)
            with lock:
                running -= 1
            return "hashed"

        with mock.patch.object(security.password_hash, "hash", side_effect=slow_hash):
            with ThreadPoolExecutor(max_workers=PASSWORD_HASH_CONCURRENCY * 3) as pool:
                list(pool.map(security.hash_password, ["pw"] * (PASSWORD_HASH_CONCURRENCY * 3)))

        self.assertEqual(peak, PASSWORD_HASH_CONCURRENCY)


if __name__ == "__main__":
    unittest.main()
