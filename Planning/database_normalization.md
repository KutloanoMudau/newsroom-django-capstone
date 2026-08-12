# Database normalization notes (up to 3NF)

## Entities
- `CustomUser`
- `Publisher`
- `Article`
- `Newsletter`
- Join tables for many-to-many:
  - `CustomUser.publisher_subscriptions`
  - `CustomUser.journalist_subscriptions`
  - `Newsletter.articles`

## 1NF
- All fields are atomic (no repeating groups in one column).
- Multi-valued relationships are moved into M2M join tables.

## 2NF
- Tables with surrogate keys (`id`) have non-key attributes dependent on whole key.
- Join tables are composite-key driven and only hold relationship data.

## 3NF
- No non-key attribute depends on another non-key attribute.
- Publisher details live in `Publisher`, not duplicated in `Article`.
- User role/group membership is centralized in `CustomUser` + Django `Group`.

## Relationship constraints
- `Article` enforces XOR ownership: either `author` or `publisher`.
- `Newsletter` supports many-to-many with approved content workflows.
