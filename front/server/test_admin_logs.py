import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.team_game import router
from server.team_store import admin, database


class AdminLogsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        db_path = str(Path(temp.name) / 'logs.sqlite3')
        env = patch.dict('os.environ', TEAM_GAME_DB_PATH=db_path)
        env.start()
        self.addCleanup(env.stop)
        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[admin] = lambda: None
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        with database(write=True) as db:
            self.uid = db.execute("""
                INSERT INTO users(email, password_hash, nickname, role, created_at)
                VALUES ('logs@example.test', 'unused', 'logs', 'user', '2026-12-15')
            """).lastrowid
            self.gid = db.execute("""
                INSERT INTO games(user_id, category_id, word_id, status, started_at)
                SELECT ?, category_id, id, 'in_progress', '2026-12-15' FROM words LIMIT 1
            """, (self.uid,)).lastrowid
        self.add_logs(range(1, 206))

    def add_logs(self, numbers, status='success'):
        with database(write=True) as db:
            db.executemany("""
                INSERT INTO ai_call_logs(request_id, user_id, game_id, status, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, [(str(n), self.uid, self.gid, status,
                   '2026-12-15T23:59:59' if n < 10 else '2026-12-16T00:00:00')
                  for n in numbers])

    def page(self, **params):
        response = self.client.get('/api/admin/logs', params=params)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_cursor_survives_insert_and_crosses_day_boundary(self):
        filters = dict(user_id=self.uid, game_id=self.gid, status='success')
        self.add_logs([0], 'error')
        page = self.page(**filters)
        self.assertEqual(set(page), {'limit', 'next_cursor', 'items'})
        self.assertEqual(page['limit'], 100)
        self.assertTrue(page['next_cursor'].startswith('2026-12-16:'))
        self.add_logs([206])
        ids = []
        for count in (100, 100, 5):
            self.assertEqual(len(page['items']), count)
            ids.extend(int(row['request_id']) for row in page['items'])
            if count == 100:
                page = self.page(**filters, before=page['next_cursor'])
        self.assertIsNone(page['next_cursor'])
        self.assertEqual(ids, list(range(205, 0, -1)))
        self.assertEqual(self.page(limit=1)['items'][0]['request_id'], '206')
        self.assertIsNone(self.page(limit=1, status='error')['next_cursor'])
        self.assertEqual(self.page(user_id=self.uid + 1)['items'], [])

    def test_offset_and_invalid_positions(self):
        page = self.page(offset=200, limit=20)
        self.assertEqual(page['total'], 205)
        self.assertEqual(len(page['items']), 5)
        for params in ({'before': 'bad'}, {'before': '2026-12-01:1'},
                       {'before': '2026-12-15:1', 'offset': 0}, {'limit': 101}):
            response = self.client.get('/api/admin/logs', params=params)
            self.assertIn(response.status_code, (400, 422))
