# Newsroom Application

Django news platform with role-based access for readers, journalists, and editors.
Articles go through editorial approval, readers can subscribe to publishers or
journalists, and a REST API exposes the same workflows.

## Prerequisites

- Python 3.9+ (3.11 recommended)
- MariaDB or MySQL 10.5+ / 8.0+ **or** SQLite for a quick local/Docker demo
- `git`
- Docker (optional, for container runs)

This project uses **PyMySQL** (pure Python) as the MySQL/MariaDB driver, so no
native MariaDB client libraries are required for `pip install`.

## Secrets and configuration

Do **not** commit real passwords, API tokens, or production secret keys.

1. Copy `.env.example` to `.env` (`.env` is gitignored).
2. Set your own values for:
   - `DJANGO_SECRET_KEY`
   - `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`
   - optional `X_POST_ENDPOINT` for the approval webhook
3. For a quick demo without MariaDB, set `USE_SQLITE=1`.

---

## Run with a virtual environment (venv)

### 1. Clone and enter the project

```bash
git clone <repository-url> news_application
cd news_application
```

### 2. Create and activate a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

On Windows (PowerShell):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure the database

**Option A — SQLite (fastest):**

```bash
export USE_SQLITE=1
```

**Option B — MariaDB/MySQL:**

```bash
sudo mysql
```

```sql
CREATE DATABASE newsroom_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'newsroom_user'@'localhost' IDENTIFIED BY 'YOUR_PASSWORD_HERE';
GRANT ALL PRIVILEGES ON newsroom_db.* TO 'newsroom_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

Then export credentials you chose (do not commit them):

```bash
export DB_NAME=newsroom_db
export DB_USER=newsroom_user
export DB_PASSWORD=YOUR_PASSWORD_HERE
export DB_HOST=127.0.0.1
export DB_PORT=3306
export DJANGO_SECRET_KEY='replace-with-your-own-secret'
```

### 5. Migrate and run

```bash
python manage.py migrate
python manage.py createsuperuser   # optional
python manage.py runserver
```

Visit: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)

- Register: `/register/`
- Login: `/login/`
- Admin: `/admin/`
- API examples: `/api/articles/`

---

## Run with Docker

### Single container (SQLite — works on Docker Playground)

```bash
docker build -t newsroom-app .
docker run --rm -p 8000:8000 \
  -e DJANGO_SECRET_KEY='replace-with-your-own-secret' \
  -e USE_SQLITE=1 \
  -e DJANGO_ALLOWED_HOSTS='*' \
  newsroom-app
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/).

### Optional Compose stack (app + MariaDB)

Create a local `.env` (gitignored) or export variables, then:

```bash
docker compose up --build
```

Compose defaults in `docker-compose.yml` are for local demos only — change
`DB_PASSWORD`, `MYSQL_PASSWORD`, and `DJANGO_SECRET_KEY` before any shared use.

---

## Documentation

Sphinx HTML docs are committed under `docs/_build/html/`.

Open `docs/_build/html/index.html` in a browser, or rebuild:

```bash
pip install -r requirements.txt
cd docs
sphinx-build -b html . _build/html
```

---

## Roles

| Role | Capabilities |
|------|--------------|
| Reader | View approved articles and newsletters; manage subscriptions via API |
| Journalist | Create/update/delete own articles and newsletters |
| Editor | Review queue, approve/edit/delete articles, manage newsletters and publishers |

Password reset is available from the login page (`/password-reset/`).

## Notes

- Email addresses must be unique across all accounts.
- Editors and journalists can create or join a publisher during registration.
- Editors can also create publishers and assign staff after login.
- Newsletters may only include approved articles.
