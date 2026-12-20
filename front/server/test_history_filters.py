import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from server.team_game import router
from server.team_store import current_user, database, install_errors


class HistoryFiltersTest(unittest.TestCase):
    def test_status_pages_and_totals(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(
            'os.environ', TEAM_GAME_DB_PATH=str(Path(folder) / 'games.sqlite3')
        ):
            app = FastAPI()
            install_errors(app)
            app.include_router(router)
            with database(write=True) as db:
                owners = [db.execute("""
                    INSERT INTO users(email,password_hash,nickname,role,created_at)
                    VALUES (?, 'unused', 'test', 'user', '2026-12-20')
                """, (email,)).lastrowid for email in ('a@example.test', 'b@example.test')]
            app.dependency_overrides[current_user] = lambda: {'id': owners[0]}
            with TestClient(app) as client:
                self.assertEqual(client.get('/api/games?status=success').json()['items'], [])
                states = ['success', 'failed', 'given_up', 'in_progress', 'success']
                with database(write=True) as db:
                    ids = [db.execute("""
                        INSERT INTO games(user_id,category_id,word_id,status,started_at)
                        SELECT ?, category_id,id,?, '2026-12-20' FROM words LIMIT 1
                    """, (owner, status)).lastrowid
                        for owner in owners for status in states]
                games = client.get('/api/games').json()
                self.assertEqual([g['id'] for g in games['items']], ids[:5][::-1])
                for status in set(states):
                    page = client.get('/api/games', params={'status': status}).json()
                    self.assertEqual(page['total'], states.count(status))
                    self.assertEqual([g['status'] for g in page['items']], [status] * page['total'])
                    if status == 'in_progress':
                        self.assertIsNone(page['items'][0]['answer'])
                page = client.get('/api/games?status=success&limit=1&offset=1').json()
                self.assertEqual(page['items'][0]['id'], ids[0])
                self.assertEqual((page['total'], page['limit'], page['offset']), (2, 1, 1))
                self.assertEqual(client.get('/api/games?status=other').status_code, 400)
                stats = client.get('/api/me/stats').json()
                self.assertEqual(stats['total'], 5)
                self.assertEqual(stats, client.get('/api/games/stats').json())
