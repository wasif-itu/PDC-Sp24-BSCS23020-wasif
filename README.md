Muhammad Wasif - BSCS23020

# StudySync Resilience Demo

This repository contains a minimal FastAPI implementation for Assignment 4 in Parallel and Distributed Computing. It demonstrates Problem 3, Fault Tolerance, by comparing a naive synchronous LLM endpoint with a resilient endpoint protected by a Circuit Breaker and fallback response.

Every API response includes the required header:

```text
X-Student-ID: BSCS23020
```

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run the API

```bash
uvicorn app.main:app --reload
```

The app runs at:

```text
http://127.0.0.1:8000
```

## Run the Tests

```bash
pytest
```

The tests verify:

- All responses include `X-Student-ID: BSCS23020`.
- The naive endpoint waits for the failing LLM before returning an error.
- The resilient endpoint opens the circuit and returns fallback responses quickly.

## Demo Commands

Start the server:

```bash
uvicorn app.main:app --reload
```

In a second terminal, run:

```bash
python scripts/demo_requests.py
```

For the video, show:

1. `/llm/naive` waits before failing.
2. `/llm/resilient` returns fallback responses.
3. After two failures, the circuit is open and the third resilient call fails fast.
4. The `X-Student-ID` response header appears in the script output.
