import unittest
from fastapi.testclient import TestClient
from server.app import app, users_db, chat_logs, seed_users


class FlowTest(unittest.TestCase):
    def setUp(self):
        users_db.clear()
        chat_logs.clear()
        seed_users()
        self.a = TestClient(app)
        self.b = TestClient(app)

    def test_signup_login_chat_and_logout(self):
        self.assertEqual(self.a.get('/api/me/chats').status_code, 401)
        for client, name in ((self.a, 'alice'), (self.b, 'bob')):
            self.assertEqual(client.post('/api/signup', json={'id': name, 'password': 'secret123', 'email': name+'@example.test', 'nickname': name}).status_code, 201)
            self.assertEqual(client.post('/api/login', json={'id': name, 'password': 'secret123'}).status_code, 200)
        self.assertEqual(self.a.post('/api/chat', json={'message': 'hello'}).json()['answer'], 'Echo: hello')
        self.assertEqual(len(self.a.get('/api/me/chats').json()['chats']), 1)
        self.assertEqual(self.b.get('/api/me/chats').json()['chats'], [])
        self.a.post('/api/logout')
        self.assertEqual(self.a.get('/api/me').status_code, 401)

    def test_seeded_accounts_and_admin_authorization(self):
        self.assertEqual(self.a.get('/api/admin/members').status_code, 401)
        self.assertEqual(self.a.post('/api/login', json={'id': 'codyssey', 'password': 'codyssey'}).status_code, 200)
        self.assertEqual(self.a.get('/api/admin/members').status_code, 403)
        self.assertEqual(self.a.get('/api/admin/chats').status_code, 403)
        self.assertEqual(self.b.post('/api/login', json={'id': 'admin', 'password': 'admin'}).json()['is_admin'], True)
        members = self.b.get('/api/admin/members')
        self.assertEqual(members.status_code, 200)
        self.assertTrue({'admin', 'codyssey'} <= {member['id'] for member in members.json()['members']})
        self.a.post('/api/chat', json={'message': 'test'})
        self.assertEqual(self.b.get('/api/admin/chats').json()['chats']['codyssey'][0]['question'], 'test')


if __name__ == '__main__':
    unittest.main()
