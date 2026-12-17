# CoreBank QE Portfolio

A mock-first banking funds-transfer Quality Engineering portfolio built with **FastAPI**, **Pytest**, **Playwright**, and **GitHub Actions**. It demonstrates API contract and idempotency testing, negative/security validation, Page Object Model (POM) UI automation, and multi-stage CI/CD.

## Tech Stack

- **Mock Server & UI:** FastAPI, Uvicorn, Pydantic, HTML/JS (`mock_api/`)
- **Test Framework:** Pytest (`--strict-markers`, parametrized test cases)
- **API & Security Testing:** `requests` session fixtures, idempotency verification, auth/ownership (`403`) & input validation
- **UI Automation:** Playwright (`chromium`) with Page Object Model (`pages/`)
- **CI/CD:** GitHub Actions (`.github/workflows/qe-pipeline.yml`) with `api-tests` and `ui-tests` jobs

## Project Structure

```text
corebank/
├── .github/
│   └── workflows/
│       └── qe-pipeline.yml       # Multi-stage CI/CD (api-tests -> ui-tests)
├── mock_api/
│   ├── app.py                    # FastAPI mock endpoints, ledger & validation rules
│   └── static/
│       └── index.html            # Mock transfer UI
├── pages/
│   └── transfer_page.py          # Playwright Page Object Model for transfer flow
├── tests/
│   ├── api/
│   │   └── test_transfers_api.py # Idempotency, auth/403, balance & input validation tests
│   └── ui/
│       └── test_transfers_ui.py  # End-to-end Playwright browser transfer test
├── conftest.py                   # Shared fixtures & base URL configuration
├── pytest.ini                    # Test paths, markers & CLI options
├── requirements.txt              # Python dependencies
└── README.md                     # Project documentation