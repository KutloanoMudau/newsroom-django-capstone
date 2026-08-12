# REST API Design

Base URL: `/api/`  
Auth: Token authentication (`Authorization: Token <key>`)

## Authentication endpoints
- `POST /api/token/` - default DRF token endpoint.
- `POST /api/login/` - returns token with user metadata (id, username, role).

## Article endpoints
- `GET /api/articles/` - all approved articles for readers; broader access for editors/journalists.
- `GET /api/articles/subscribed/` - reader's approved feed from subscribed publishers/journalists.
- `GET /api/articles/<id>/` - retrieve one article.
- `POST /api/articles/` - create article (journalist only).
- `PUT /api/articles/<id>/` - update article (editor/journalist).
- `DELETE /api/articles/<id>/` - delete article (editor/journalist).
- `POST /api/articles/<id>/approve/` - approve article (editor only).

## Subscription endpoints (readers only)
- `GET /api/subscriptions/` - list the reader's journalist and publisher subscriptions.
- `PUT /api/subscriptions/` - replace the full subscription lists (`journalist_ids`, `publisher_ids`).
- `DELETE /api/subscriptions/` - clear all subscriptions.
- `POST /api/subscriptions/journalists/<id>/` - subscribe to a journalist.
- `DELETE /api/subscriptions/journalists/<id>/` - unsubscribe from a journalist.
- `POST /api/subscriptions/publishers/<id>/` - subscribe to a publisher.
- `DELETE /api/subscriptions/publishers/<id>/` - unsubscribe from a publisher.

On article approval, subscribed readers are emailed and an X integration POST is sent.

## Supporting endpoints
- `GET /api/newsletters/`, `POST /api/newsletters/`
- `GET /api/newsletters/<id>/`, `PUT /api/newsletters/<id>/`, `DELETE /api/newsletters/<id>/`
- `GET /api/publishers/`
- `GET /api/users/`
