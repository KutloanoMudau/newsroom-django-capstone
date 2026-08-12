# Sequence diagrams

## Article approval (notify subscribers)

```mermaid
sequenceDiagram
    actor Journalist
    actor Editor
    actor Reader
    participant API as News API
    participant DB as Database
    participant Mail as Email Backend
    participant X as X Integration

    Journalist->>API: POST /api/articles/
    API->>DB: Save article (approved=False)
    API-->>Journalist: 201 Created

    Editor->>API: POST /api/articles/{id}/approve/
    API->>DB: Mark approved + approved_by + approved_at
    API->>DB: Resolve subscribed readers
    API->>Mail: Send approved article email
    API->>X: POST article payload via requests
    API-->>Editor: 200 OK

    Reader->>API: GET /api/articles/subscribed/
    API->>DB: Fetch approved subscribed articles
    API-->>Reader: JSON list
```

## Subscription CRUD

### CREATE — subscribe to a journalist or publisher

```mermaid
sequenceDiagram
    actor Reader
    participant API as News API
    participant DB as Database

    Reader->>API: POST /api/subscriptions/journalists/{id}/
    API->>DB: Add journalist to reader.journalist_subscriptions
    API-->>Reader: 201 subscribed=true

    Reader->>API: POST /api/subscriptions/publishers/{id}/
    API->>DB: Add publisher to reader.publisher_subscriptions
    API-->>Reader: 201 subscribed=true
```

### READ — view current subscriptions

```mermaid
sequenceDiagram
    actor Reader
    participant API as News API
    participant DB as Database

    Reader->>API: GET /api/subscriptions/
    API->>DB: Load journalist_subscriptions and publisher_subscriptions
    API-->>Reader: 200 journalists[] + publishers[]
```

### UPDATE — replace subscription lists

```mermaid
sequenceDiagram
    actor Reader
    participant API as News API
    participant DB as Database

    Reader->>API: PUT /api/subscriptions/ {journalist_ids, publisher_ids}
    API->>DB: Replace journalist_subscriptions and publisher_subscriptions
    API-->>Reader: 200 updated subscription lists
```

### DELETE — unsubscribe or clear all

```mermaid
sequenceDiagram
    actor Reader
    participant API as News API
    participant DB as Database

    Reader->>API: DELETE /api/subscriptions/journalists/{id}/
    API->>DB: Remove journalist from subscriptions
    API-->>Reader: 200 subscribed=false

    Reader->>API: DELETE /api/subscriptions/
    API->>DB: Clear all journalist and publisher subscriptions
    API-->>Reader: 200 empty subscription lists
```
