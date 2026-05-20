# Assignment 4 Report: Building Resilient Distributed Systems

Muhammad Wasif - BSCS23020

## Part 1: Analyze the Mess

StudySync fails because its MVP treats distributed components as if they were local, reliable, and sequential. The frontend, FastAPI backend, database, Clerk, and external LLM provider communicate over networks where messages can be delayed, duplicated, dropped, or processed concurrently.

The synchronization issue occurs during the document update lifecycle. Two users read the same document version from the database, edit independently, and submit updates through the API. In the naive design, the backend writes the incoming request directly to the document row without checking whether the row changed since the user first read it. The second write overwrites the first write, creating a Lost Update anomaly. The root cause is missing concurrency control at the API/database boundary.

The coordination issue occurs because Clerk and the backend are separate systems. Clerk sends subscription changes through webhooks, and the backend updates its local user state when it receives those events. If a cancellation webhook is dropped during a network blip, the backend never learns that the subscription changed. Since the naive design treats webhook delivery as guaranteed and does not reconcile state later, the local database remains permanently inconsistent with Clerk.

The fault-tolerance issue occurs because the backend waits synchronously for the external LLM provider. When the provider becomes slow or unavailable, FastAPI request handlers remain occupied until the timeout completes. If many users trigger LLM calls at once, blocked requests consume server capacity and the LLM provider becomes a single point of failure for the whole application.

## Part 2: Design a Better System

For synchronization, StudySync should use optimistic locking. Each document row should include a `version` column. When a user reads a document, the API returns both the document content and its current version. When the user saves, the API updates the row only if the submitted version still matches the database version. If another user already updated the document, the update fails with `409 Conflict`, and the client must reload, merge, or ask the user to resolve the conflict. This preserves consistency without taking database locks during normal editing.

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

For coordination, the webhook handler should be idempotent and retryable. Every Clerk event has an event ID that should be stored as an idempotency key. When a webhook arrives, the backend first checks whether that event ID was already processed. If yes, it returns success without applying the change again. If not, it records the event and updates the subscription state in one transaction. Failed processing should be retried with exponential backoff. After repeated failures, the event should move to a dead-letter queue for manual inspection. A scheduled reconciliation job should also compare local subscription state against Clerk so that a permanently missed webhook cannot leave the system inconsistent forever.

For fault tolerance, external LLM calls should be protected by a Circuit Breaker. In the closed state, requests call the provider normally. After a configured number of failures or timeouts, the circuit opens and the backend stops calling the provider for a short recovery period. During that period, the API returns a fallback response such as “AI tutor is temporarily unavailable.” After the timeout, the circuit becomes half-open and allows a trial request. If it succeeds, the circuit closes; if it fails, it opens again. This prevents a failing dependency from consuming all backend capacity.

The CAP trade-off is that StudySync should prefer consistency for shared document writes and subscription state, but availability for optional LLM features. Optimistic locking may reject a write and ask the user to retry, increasing latency slightly but preventing lost updates. Webhook retries and reconciliation favor eventual consistency across Clerk and the backend rather than assuming instant coordination. For LLM requests, the circuit breaker favors availability and low latency over perfect feature completeness: users get a fallback response quickly instead of waiting for a broken provider.

## Part 3: Fix It

The submitted code implements the Circuit Breaker pattern for the LLM failure. The naive endpoint waits for the fake LLM provider and returns an error only after the delay. The resilient endpoint records failures, opens the circuit after two failures, and returns a fallback response immediately while the circuit is open. FastAPI middleware adds `X-Student-ID: BSCS23020` to every response. The tests simulate provider failure and prove that the resilient endpoint fails fast after the circuit opens.
