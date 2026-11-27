from fastapi.testclient import TestClient
from app.models.users import Users
from unittest.mock import AsyncMock, patch
from app.main import limiter
from sqlmodel import Session, select
from app.security import get_current_user
from app.main import app
from app.models.summary import Summary
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from app.services.summarizer import SummarizerServiceError

#limiter.enabled = False

class TestSummarizeText:
    def _override_user(self, session: Session) -> Users:
        user = Users(
            username="sample_username",
            email="sampleemail@example.com",
            password="pass1"
        )

        session.add(user)
        session.commit()
        session.refresh(user)
        return user

    def test_create_summary_success(self, client: TestClient, session: Session):
        user = self._override_user(session)
        app.dependency_overrides[get_current_user] = lambda: user
        fake_llm_output = SimpleNamespace(
            title="Test Summary Title",
            summary="First second third fourth",
        )

        try:
            with patch(
                    "app.router.summarize.summarize_text",
                    new_callable=AsyncMock,
                    return_value=fake_llm_output,
            ) as mock_summarize:
                res = client.post("/summarize/", json={
                    "text": "A long piece of text that needs to be summarized.",
                    "style": "brief",
                    "max_words": 20,
                })
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        assert res.status_code == 201
        data = res.json()
        assert data["title"] == "Test Summary Title"
        assert data["summary"] == "First second third fourth"
        assert data["word_count"] == 4

        mock_summarize.assert_awaited_once_with(
            text="A long piece of text that needs to be summarized.",
            style="brief",
            max_words=20,
        )

        saved = session.exec(
            select(Summary).where(Summary.user_id == user.user_id)
        ).first()

        assert saved is not None
        assert saved.word_count == 4

    def test_create_summary_with_error(self, client: TestClient, session: Session):
        user=self._override_user(session)
        app.dependency_overrides[get_current_user] = lambda: user

        try:
            with patch(
                    "app.router.summarize.summarize_text",
                    new_callable=AsyncMock,
                    side_effect=SummarizerServiceError("Ollama unavailable", status_code=502),
            ):
                res = client.post("/summarize/", json={
                    "text": "A long piece of text that needs to be summarized.",
                    "style": "brief",
                    "max_words": 20,
                })
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        assert res.status_code == 502
        assert "Ollama unavailable" in res.json()["detail"]

class TestGetCreatedSummaries:
    def _override_user(
            self,
            session,
            username: str,
            email: str,
            password: str
    ) -> Users:
        user = Users(
            username=username,
            email=email,
            password=password
        )

        session.add(user)
        session.commit()
        session.refresh(user)
        return user

    def _create_summary(
            self,
            session: Session,
            user_id: int,
            title: str,
            summary_text: str,
            style: str = "brief",
    ) -> Summary:
        record = Summary(
            user_id=user_id,
            title=title,
            summary=summary_text,
            style=style,
            word_count=len(summary_text.split()),
        )
        session.add(record)
        session.commit()
        session.refresh(record)
        return record

    def test_get_user_summaries_returns_only_owned_records(self, client: TestClient, session: Session):
        user=self._override_user(
            session,
            username="test_user",
            email="testuser@example.com",
            password="pass1"
        )
        user1=self._override_user(
            session,
            username="test_user1",
            email="testuser1@example.com",
            password="pass2"
        )
        s1 = self._create_summary(session, user.user_id, "First Note", "One two three", "brief")
        s2 = self._create_summary(session, user.user_id, "Second Note", "Four five", "bullet")
        # Should NOT appear in Alice's response
        self._create_summary(session, user1.user_id, "Bob Note", "Secret bob text", "brief")

        app.dependency_overrides[get_current_user] = lambda: user

        try:
            response = client.get("/summarize/")
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        assert response.status_code == 200, response.json()

        data = response.json()

        items = data if isinstance(data, list) else None
        assert items is not None
        assert len(items) == 2

        by_title = {item["title"]: item for item in items }
        assert set(by_title.keys()) == {"First Note", "Second Note"}
        assert by_title["First Note"]["summary"] == "One two three"
        assert by_title["First Note"]["word_count"] == 3
        assert by_title["First Note"]["summary_id"] == s1.summary_id  # adjust PK field name if needed

        assert by_title["Second Note"]["word_count"] == 2
        assert by_title["Second Note"]["summary_id"] == s2.summary_id


    def get_user_summary_returns_user_owned_by_id_specified(self, client: TestClient, session: Session):
        user=self._override_user(
            session,
            username="test_user",
            email="testuser@example.com",
            password="pass1"
        )
        app.dependency_overrides[get_current_user] = lambda: user
        summary1 = self._create_summary(session, user.user_id, "First Note", "One two three", "brief")
        summary2 = self._create_summary(session, user.user_id, "Second Note", "Four five", "bullet")

        try:
            response1=client.get(f"/summarize/{summary1.summary_id}")
            response2=client.get(f"/summarize/{summary2.summary_id}")
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        assert response1.status_code, response2.status_code == 200

        assert response1.json()["title"] == "First Note"
        assert response2.json()["title"] == "Second Note"

class TestDeleteSummary:
    def _override_user(self, session: Session) -> Users:
        user = Users(
            username="sample_username",
            email="sampleemail@example.com",
            password="pass1"
        )

        session.add(user)
        session.commit()
        session.refresh(user)
        return user

    def _create_summary(self, user_id: int, session: Session) -> Summary:
        summary = Summary(
            user_id=user_id,
            title="Title sample",
            summary="One two three four",
            style="brief",
            word_count=4
        )

        session.add(summary)
        session.commit()
        session.refresh(summary)

        return summary

    def test_delete_summary(self, client: TestClient, session: Session):
        user=self._override_user(session)
        app.dependency_overrides[get_current_user] = lambda: user
        summary=self._create_summary(user.user_id, session)

        try:
            response=client.delete(f"/summarize/{summary.summary_id}")
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        assert response.status_code == 204

class TestUpdateSummary:
    def _create_user(self, session: Session, username: str, email: str) -> Users:
        user = Users(username=username, email=email, password="hashed_password")
        session.add(user)
        session.commit()
        session.refresh(user)
        return user

    def _create_summary(self, session: Session, user_id: int) -> Summary:
        record = Summary(
            user_id=user_id,
            title="Original Title",
            summary="Alpha beta gamma",
            style="brief",
            word_count=3,
        )
        session.add(record)
        session.commit()
        session.refresh(record)
        return record

    def test_update_summary_title_not_call_summarize_text(self, client: TestClient, session: Session):
        user=self._create_user(session, "test_user", "testuser@example.com")
        app.dependency_overrides[get_current_user] = lambda: user
        summary=self._create_summary(session, user.user_id)

        try:
           with patch(
               "app.router.summarize.summarize_text",
                new_callable=AsyncMock,
           ) as mock_summarizer:
               response=client.patch(
                   f"/summarize/{summary.summary_id}",
                   json={"title": "New Title"}
               )
        finally:
            app.dependency_overrides.pop(get_current_user, None)
        assert response.status_code == 200
        assert response.json()["title"] == "New Title"
        assert response.json()["summary"] == "Alpha beta gamma"
        mock_summarizer.assert_not_awaited()

    def test_update_summary_title_text_calling_summarize_text(self, client: TestClient, session: Session):
        user=self._create_user(session, "test_user1", "testuser1@example.com")
        app.dependency_overrides[get_current_user] = lambda: user
        user_id = user.user_id
        assert user_id
        summary=self._create_summary(session, user_id)

        fake_llm_output = SimpleNamespace(
            title="Regenerated Title",
            summary="Alpha beta gamma delta epsilon",
        )

        try:
            with patch(
                    "app.router.summarize.summarize_text",
                    new_callable=AsyncMock,
                    return_value=fake_llm_output
            ) as mock_summarizer:
                response=client.patch(
                    f"/summarize/{summary.summary_id}",
                    json={
                       "title": "My old summary Title",
                       "text": "This is my new text i need to be summarised"
                    }
                )
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Regenerated Title"
        assert data["summary"] == "Alpha beta gamma delta epsilon"
        mock_summarizer.assert_awaited_once()

    def test_wrong_user_gets_404_and_cannot_modify_summary(self, client: TestClient, session: Session):
        user=self._create_user(session, "test_user", "testuser@example.com")
        intruder=self._create_user(session, "test_user1", "testuser1@example.com")
        summary=self._create_summary(session, user.user_id)
        app.dependency_overrides[get_current_user] = lambda: intruder

        try:
            with patch(
                "app.router.summarize.summarize_text",
                new_callable=AsyncMock
            ) as mock_summarizer:
                response=client.patch(
                    f"/summarize/{summary.summary_id}",
                    json={
                        "title": "My old summary Title",
                        "text": "This is my new text i need to be summarised"
                    }
                )
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        assert response.status_code == 404
        assert response.json()["detail"] == "Summary not found"
        mock_summarizer.assert_not_awaited()

    def test_resummarize_service_error_returns_upstream_status(
            self, client: TestClient, session: Session
    ):
        user = self._create_user(session, "carol", "carol@example.com")
        record = self._create_summary(session, user.user_id)
        app.dependency_overrides[get_current_user] = lambda: user

        try:
            with patch(
                    "app.router.summarize.summarize_text",
                    new_callable=AsyncMock,
                    side_effect=SummarizerServiceError("Ollama unavailable", status_code=502),
            ):
                res = client.patch(
                    f"/summarize/{record.summary_id}",
                    json={"text": "Text causing failure", "style": "brief", "max_words": 15},
                )
        finally:
            app.dependency_overrides.pop(get_current_user, None)

        assert res.status_code == 502
        assert "Ollama unavailable" in res.json()["detail"]

class TestSummaryRateLimit:
    def _create_user(self, session: Session, username: str, email: str) -> Users:
        user = Users(username=username, email=email, password="hashed_password")
        session.add(user)
        session.commit()
        session.refresh(user)
        return user

    def _reset_limiter(self) -> None:
        limiter = getattr(app.state, "limiter", None)
        if limiter is not None and hasattr(limiter, "_storage"):
            limiter._storage.reset()

    def test_post_summary_enforces_rate_limit(
            self, client: TestClient, session: Session
    ):
        self._reset_limiter()
        user = self._create_user(session, "rate_user", "rate@example.com")
        app.dependency_overrides[get_current_user] = lambda: user

        fake_llm = SimpleNamespace(
            title="Quick Summary",
            summary="Concise summary output.",
        )
        payload = {
            "title": "Sample Note",
            "text": "Longer source text that needs to be summarized.",
            "style": "brief",
            "max_words": 20,
        }

        # Adjust `limit` to match your endpoint's configured per-window quota
        limit = 5
        try:
            with patch(
                    "app.router.summarize.summarize_text",
                    new_callable=AsyncMock,
                    return_value=fake_llm,
            ):
                for _ in range(limit):
                    ok_res = client.post("/summarize/", json=payload)
                    assert ok_res.status_code in (200, 201), ok_res.json()

                limited_res = client.post("/summarize/", json=payload)
                assert limited_res.status_code == 429
        finally:
            app.dependency_overrides.pop(get_current_user, None)
            self._reset_limiter()

    def test_hourly_window_blocks_after_thirty_requests_across_minutes(self, client: TestClient, session: Session):
        self._reset_limiter()
        user = self._create_user(session, "test_user", "testuser@example.com")
        app.dependency_overrides[get_current_user] = lambda: user

        payload = {
            "title": "Hourly Cap Test",
            "text": "Testing sustained hourly quota across multiple minute buckets.",
            "style": "brief",
        }

        fake_llm = SimpleNamespace(
            title="Quick Summary",
            summary="Concise summary output.",
        )

        base_time = datetime(2026, 11, 26, 14, 0, 0, tzinfo=timezone.utc)
        now_holder = {"current": base_time}

        try:
           with (
              patch("limits.storage.memory.time.time", side_effect=lambda: now_holder["current"].timestamp()),
              patch("app.router.summarize.summarize_text", new=AsyncMock(return_value=fake_llm)),
           ):
            # 6 minute windows * 5 requests = 30 requests within the same hour
            for minute_offset in range(6):
                now_holder["current"] = base_time + timedelta(minutes=minute_offset)
                for _ in range(5):
                    res = client.post("/summarize/", json=payload)
                    assert res.status_code in (200, 201), res.text

            # Move to minute 6 (still inside the same hour): minute window resets, hourly stays full
            now_holder["current"] = base_time + timedelta(minutes=6)
            blocked = client.post("/summarize/", json=payload)
            assert blocked.status_code == 429
        finally:
            app.dependency_overrides.pop(get_current_user, None)
































