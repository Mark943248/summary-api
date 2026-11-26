from app.main import app, limiter
from sqlmodel import Session
from app.models.users import Users
from fastapi.testclient import TestClient
from sqlmodel import select

limiter.enabled = False

class TestUserSignup:
    """UNITTESTS testing user creation"""
    VALID_USER = {
        "username": "user1",
        "email": "testuser@example.com",
        "password": "pass1"
    }

    def test_create_users(self, client: TestClient, session: Session):
        response = client.post(
            "/users/signup",
            json={**self.VALID_USER}
        )

        assert response.status_code == 201
        assert response.json()["message"] == "user created successfully login to verify"

    def test_create_users_with_existing_email(self, client: TestClient, session: Session):
        response = client.post(
            "/users/signup",
            json={**self.VALID_USER}
        )

        assert response.status_code == 201
        duplicate_response = client.post(
            "/users/signup",
            json={**self.VALID_USER, "username": "user2"}
        )
        assert duplicate_response.status_code in (400, 409)
        assert duplicate_response.json()["detail"] == "A user with this username or email already exists."

    def test_create_users_with_existing_username(self, client: TestClient, session: Session):
        response = client.post(
            "/users/signup",
            json={**self.VALID_USER}
        )

        assert response.status_code == 201
        duplicate_response = client.post(
            "/users/signup",
            json={**self.VALID_USER, "email": "testuser1@example.com"}
        )
        assert duplicate_response.status_code in (400, 409)
        assert duplicate_response.json()["detail"] == "A user with this username or email already exists."

    def test_password_stored_hashed(self, client: TestClient, session: Session):
        response = client.post(
            "/users/signup",
            json={**self.VALID_USER}
        )
        assert response.status_code == 201
        result = session.exec(select(Users).where(Users.username == self.VALID_USER["username"]))
        user : Users | None = result.first()
        assert user is not None
        stored_password = user.password
        assert stored_password != self.VALID_USER["password"]

class TestUserLogin:
    """UNITTESTS testing users creation and logging """
    VALID_USER = {
        "username": "user1",
        "email": "testuser@example.com",
        "password": "pass1"
    }

    def test_create_login_user(self, client: TestClient, session: Session):
        response = client.post(
            "/users/signup",
            json={**self.VALID_USER}
        )
        assert response.status_code == 201

        login_response = client.post(
            "/users/login",
            data={
                "username": "user1",
                "password": "pass1"
            }
        )
        assert login_response.status_code == 200
        assert login_response.json()["message"] == "User successfully logged in"
        assert login_response.json()["token"]

    def test_login_user_with_invalid_username(self, client: TestClient, session: Session):
        response = client.post(
            "/users/signup",
            json={**self.VALID_USER}
        )
        assert response.status_code == 201

        login_response = client.post(
            "/users/login",
            data={
                "username": "user2",
                "password": "pass1"
            }
        )
        assert login_response.status_code == 401
        assert login_response.json()["detail"] == "invalid credentials"

    def test_login_user_with_invalid_password(self, client: TestClient, session: Session):
        response = client.post(
            "/users/signup",
            json={**self.VALID_USER}
        )
        assert response.status_code == 201

        login_response = client.post(
            "/users/login",
            data={
                "username": "user1",
                "password": "pass2"
            }
        )
        assert login_response.status_code == 401
        assert login_response.json()["detail"] == "invalid credentials"











