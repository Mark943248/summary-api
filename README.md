# summary-api

# Text Summarization CRUD API

A FastAPI backend service for generating, listing, updating, and deleting LLM-powered text summaries with per-user ownership enforcement, SlowAPI rate limiting, and `pytest` test coverage.

---

## Features

* **Authenticated CRUD Lifecycle:** Create (`POST`), list with `limit`/`offset` pagination (`GET`), partially update or re-summarize (`PATCH`), and delete (`DELETE`) summaries scoped strictly to the authenticated user.
* **Conditional Re-Summarization:** Updating metadata such as `title` mutates the record directly without calling the LLM service; supplying regeneration fields invokes the summarizer and recalculates `word_count`.
* **Rate Limiting (`SlowAPI`):** Protects resource-intensive endpoints against burst traffic and returns `429 Too Many Requests` when quotas are exceeded.
* **Automated Testing (`pytest`):** Covers happy paths, user isolation/ownership (`404`), request validation (`422`), rate limits (`429`), and mocked async LLM service calls.

---

## Tech Stack

* **Framework:** FastAPI
* **ORM & Validation:** SQLModel / Pydantic
* **Rate Limiting:** SlowAPI
* **Testing:** `pytest`, `unittest.mock.AsyncMock`

---

## Project Structure

```text
app/
├── models/  # SQLModel 
│   ├── __init__.py 
│   ├── summary.py
│   └── users.py
├── router/
│   ├── __init__.py
│   ├── summarize.py
│   └── users.py
├── schemas/
│   ├── __init__.py
│   ├── summary.py
│   ├── token.py
│   └── users.py
├── services/
│   ├── __init__.py
│   └── summarizer.py
├── tests/
│   ├── test_summarizers.py
│   └── test_users.py
├── __init__.py
├── config.py
├── conftest.py
├── database.py
├── main.py
├── rate_limit.py
└── security.py
