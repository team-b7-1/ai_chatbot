import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.db import get_session
from app.deps import get_current_user
from app.models import Category
from app.routers.categories import router


class CategoryApiTests(unittest.TestCase):
    def setUp(self):
        """테스트마다 임시 DB와 API를 준비한다."""
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        SQLModel.metadata.create_all(self.engine)

        with Session(self.engine) as session:
            session.add(
                Category(
                    code="animal",
                    name="동물",
                    description="동물을 맞혀보세요.",
                )
            )
            session.commit()

        def get_test_session():
            """실제 DB 대신 테스트 DB의 세션을 제공한다."""
            with Session(self.engine) as session:
                yield session

        def get_test_user():
            """로그인한 사용자가 있다고 가정한다."""
            return {"id": 1}

        self.app = FastAPI()
        self.app.include_router(router)
        self.app.dependency_overrides[get_session] = get_test_session
        self.app.dependency_overrides[get_current_user] = get_test_user
        self.client = TestClient(self.app)

    def tearDown(self):
        """테스트에 사용한 연결을 정리한다."""
        self.client.close()
        self.engine.dispose()

    def test_get_categories(self):
        """카테고리 목록을 명세에 맞게 반환하는지 확인한다."""
        response = self.client.get("/api/categories")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            [
                {
                    "code": "animal",
                    "name": "동물",
                    "description": "동물을 맞혀보세요.",
                }
            ],
        )


if __name__ == "__main__":
    unittest.main()