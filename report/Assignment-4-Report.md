# Assignment 4 Report

Muhammad Wasif - BSCS23020

## Part 1: Analyze the Mess

The main problem in StudySync is that the app is built like all parts of the system will always work in order and without failure. In reality, the frontend, FastAPI backend, database, Clerk, and LLM API are separate systems connected through a network. Because of this, requests can be delayed, lost, repeated, or handled at the same time.

The synchronization problem happens when two users edit the same shared document. Both users read the same old copy of the document from the database. Then both send their changes back to the API. In the current design, the backend simply writes the latest request into the database. It does not check if the document was changed by someone else after it was first loaded. So one user's update can overwrite the other user's update. This is the Lost Update anomaly, and the cause is missing concurrency control in the API and database update flow.

The coordination problem happens between Clerk and the backend. Clerk sends subscription updates using webhooks, and the backend changes the user's premium status when it receives the webhook. If the cancellation webhook is dropped because of a network issue, the backend never receives the event. The user can then stay premium in our database even though the subscription was cancelled in Clerk. This happens because the system assumes webhook delivery is guaranteed and does not have retries or a later check with Clerk.

The fault tolerance problem happens because the backend waits for the external LLM API directly. If the LLM API is down or takes a long time to respond, the FastAPI request also waits. With many users, a lot of requests can get stuck waiting for the same external service. This makes the LLM API a single point of failure for the whole app.

## Part 2: Design a Better System

For the document synchronization issue, I would use optimistic locking. Each document row should have a `version` field. When a user opens a document, the API sends back the content and the current version number. When the user saves the document, the API only updates the row if the version sent by the user still matches the version in the database. If another user already saved first, the version will be different and the API should return `409 Conflict`. Then the frontend can reload the latest version or ask the user to merge changes.

```mermaid
sequenceDiagram
    participant UserA
    participant UserB
    participant API
    participant DB

    UserA->>API: GET /documents/1
    API->>DB: Read document
    DB-->>API: content, version=7
    API-->>UserA: content, version=7

    UserB->>API: GET /documents/1
    API->>DB: Read document
    DB-->>API: content, version=7
    API-->>UserB: content, version=7

    UserA->>API: PUT /documents/1 with version=7
    API->>DB: UPDATE where id=1 and version=7
    DB-->>API: success, version=8
    API-->>UserA: 200 OK

    UserB->>API: PUT /documents/1 with version=7
    API->>DB: UPDATE where id=1 and version=7
    DB-->>API: zero rows updated
    API-->>UserB: 409 Conflict, reload latest version
```

For the Clerk coordination issue, the webhook handler should be idempotent and retryable. Each Clerk webhook event has an event ID. The backend should save this ID before applying the change, so if the same webhook comes again it will not apply the same cancellation twice. If processing fails, the event should be retried with exponential backoff. If it still fails many times, it can be moved to a dead-letter queue so it can be checked manually. A scheduled job should also compare our database with Clerk from time to time. This way, even if one webhook is missed, the backend can still fix the subscription state later.

For the LLM issue, the backend should use a Circuit Breaker. At first, the circuit is closed and requests go to the LLM API normally. After a few failures or timeouts, the circuit opens. When it is open, the backend does not keep calling the broken LLM API. It returns a fallback response quickly, for example that the AI tutor is temporarily unavailable. After a short timeout, the circuit can become half-open and allow one test request. If that request works, the circuit closes again. If it fails, the circuit opens again.

For CAP trade-offs, I would prefer consistency for document edits and subscription status because wrong data there can cause real problems. Optimistic locking may make a user retry, but it prevents one person's work from being overwritten. For Clerk webhooks, the system may not be instantly consistent all the time, but retries and reconciliation give eventual consistency. For the LLM feature, I would prefer availability and low latency. It is better to give a quick fallback message than to make the whole app wait because the LLM provider is down.

## Part 3: Fix It

For the code part, I implemented the Circuit Breaker solution for the LLM failure. The naive endpoint waits for the fake LLM service and then returns an error after the delay. The fixed endpoint records failures, opens the circuit after two failures, and then returns a fallback response immediately while the circuit is open. The FastAPI middleware adds `X-Student-ID: BSCS23020` to every response. The tests simulate the LLM failing and show that the fixed endpoint fails fast after the circuit opens.
