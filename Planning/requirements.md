# News Application Requirements

## Functional requirements
- Readers can view approved articles and newsletters.
- Editors can view, update, delete, and approve articles/newsletters.
- Journalists can create, view, update, and delete articles/newsletters.
- Articles must be associated with either one journalist or one publisher.
- Readers can subscribe to publishers and independent journalists.
- On approval, the system must email subscribers and publish an X integration POST.
- REST API must support article retrieval, subscriptions feed, CRUD, and auth token login.

## Non-functional requirements
- Role-based authorization and endpoint protection.
- Data integrity with normalized relational schema.
- Automated test coverage for role behavior and approval side effects.
- Maintainable app layering: models, views, serializers, permissions, services.
- API output in JSON.

## UI/UX plan
- Clear navigation with links to Articles and Editor Review Queue.
- Readers see Subscriptions and My Feed links to manage follows and browse subscribed content.
- Simple Bootstrap layout for readability and accessibility.
- Status messaging for login, approval, and subscribe/unsubscribe actions.
- Article cards for easy scanning with per-author/publisher subscribe buttons for readers; tabular review queue for editorial workflow.
