# 1.Project title and Overview 
 #  SkillPath

SkillPath is a Django-based career-readiness and placement platform for engineering students. It combines guided learning, skill assessments, and job-readiness tracking with tools for industry professionals and administrators.

This README describes the current repository alongside the product scope in the [SkillPath SRS](<docs/Updated SkillPath SRS .pdf>). The SRS also describes future capabilities; those are identified separately below.

# 2. Product workflow

SkillPath is designed around this cycle:

1. A candidate completes an entry test.
2. Available career roles and their learning roadmaps are presented.
3. The candidate studies curated resources and takes topic assessments.
4. Passed assessments verify skills.
5. Job and internship opportunities are matched against verified skills.
6. Candidates apply and track their applications.

# 3. User roles and current features

## Candidates

- Register, log in, and complete onboarding.
- Take an entry test and select an available target role.
- Follow a role-based roadmap with topics, prerequisites, and learning resources.
- Track resource progress and attempt topic assessments.
- Build a set of verified skills from passed assessments.
- Browse jobs and internships with readiness information based on verified skills.
- Apply to opportunities and track application status.
- Manage profile and account settings.

## Industry professionals

- Complete a professional profile and onboarding.
- Use hiring features subject to the application's verification and approval rules.
- Create and manage job or internship postings.
- Review applicants and their verified skills.

## Administrators

- Review and verify industry professionals.
- Manage and review opportunity postings.
- Use the admin portal to oversee platform content and hiring activity.

## Planned scope

The SRS describes practice-task posting and review, mentoring and question contributions, and expanded candidate proof-of-work capabilities as future or Phase 2 work. These should not be assumed to be available in the current application.

# 4. Technology

- Python 3.13
- Django 6.1
- PostgreSQL for a configured deployment; SQLite is used locally when `DATABASE_URL` is blank or still a placeholder
- Redis for caching when `CACHE_URL` is configured
- Docker Compose for the local multi-service setup
- Gunicorn and WhiteNoise for application serving and static files
- Django templates and static assets for the combined user interface; there is no separate frontend package

# 5. System Architecture


```text
+------------------------------------------------------------+
| BROWSER (Candidate, Professional, Admin)                   |
| HTML + CSS (Bootstrap) + TypeScript compiled to JavaScript |
| Assessment timer and autosave, Chart.js dashboards         |
+-----------------------------+------------------------------+
                              | HTTPS
                              v
+------------------------------------------------------------+
| RENDER - Docker container                                  |
| Gunicorn + Django (WhiteNoise serves static files)         |
|                                                            |
| apps: accounts, learning, assessments, jobs, applications, |
|       dashboard, notifications, tasks, engagement          |
| service modules hold the business rules                    |
+-------+--------------------+---------------------+---------+
        |                    |                     |
        v                    v                     v
+---------------+    +----------------+    +------------------+
| SUPABASE      |    | REDIS (free)   |    | EMAIL SERVICE    |
| PostgreSQL    |    | cache, counters|    | SMTP (free tier) |
| all app data  |    | leaderboards P2|    +------------------+
+---------------+    +----------------+

Around the system:
GitHub (code, Actions CI/CD, scheduled workflow) -> Docker Hub (images) -> Render
Sentry-type error tracker | Uptime monitor on /health/
```




# 6. Get started 
## Run locally with Docker

Prerequisites: Docker Desktop with Docker Compose.

In Windows PowerShell, from the repository root:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Open [http://localhost:8000](http://localhost:8000). The Compose `web` service applies database migrations, collects static files, and starts Gunicorn. Compose also starts PostgreSQL and Redis.

To stop the services:

```powershell
docker compose down
```

## Run locally without Docker

Prerequisites: Python 3.13.

In Windows PowerShell:

```powershell
py -3.13 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py runserver
```

With the example `DATABASE_URL` left as a placeholder, Django settings use a local SQLite database. Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

## Run checks and tests

The Docker-based checks use the Compose PostgreSQL and Redis services:

```powershell
docker compose up -d db redis
docker compose build web
docker compose run --rm web python manage.py check
docker compose run --rm web python manage.py makemigrations --check --dry-run
docker compose run --rm web python manage.py test --noinput
docker compose down
```

`makemigrations --check --dry-run` detects model changes that do not have migration files. It does not apply migrations to a production database.

# 7. Useful URLs

| Path | Purpose |
| --- | --- |
| `/` | Public landing page |
| `/login/` | Sign in |
| `/register/` | Registration |
| `/candidate/entry-test/` | Candidate entry test |
| `/candidate/roadmap/` | Candidate learning roadmap |
| `/candidate/jobs/` | Job and internship listings |
| `/employer/dashboard/` | Professional dashboard |
| `/admin/` | Django admin |
| `/health/` | JSON health check for database and cache |

Some pages require authentication and the appropriate account role.

#  8.Environment Configuration

Copy `.env.example` to `.env` for local development. Do not commit `.env` or put credentials in source files.

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Django signing key. Use a private, unique value outside local development. |
| `DEBUG` | Enables Django debug mode when set to `True`; set to `False` for deployments. |
| `DATABASE_URL` | PostgreSQL connection URL. A blank or placeholder URL selects SQLite in Django settings. |
| `DATABASE_SSLMODE` | PostgreSQL SSL mode; defaults to `require` in Django settings. |
| `CACHE_URL` | Optional Redis connection URL. |
| `POSTGRES_DB` | Compose PostgreSQL database name. |
| `POSTGRES_USER` | Compose PostgreSQL username. |
| `POSTGRES_PASSWORD` | Compose PostgreSQL password; use a URL-safe value. |

`SUPABASE_URL` and `SUPABASE_ANON_KEY` are also listed in the example environment file. The current Django settings do not read these values directly.

For deployment, configure runtime credentials in the hosting service's environment settings or a protected GitHub Environment. Never expose production credentials to pull-request jobs.

# 9. Project layout

```text
app1/          Django models, views, services, URLs, seed data, and tests
config/        Django project settings and root URL configuration
templates/     Server-rendered public, candidate, professional, and admin pages
static/        Application CSS and JavaScript
app1/migrations/
               Database schema migrations
.github/workflows/
               GitHub Actions workflows
docker-compose.yml
               Local web, PostgreSQL, and Redis services
Dockerfile     Django application container
requirements.txt
               Python dependencies
```

# 10. CI/CD status

The current workflow at `.github/workflows/ci.yml` runs on pushes and pull requests targeting `dev` and `main`. It validates the Compose configuration, builds the web image, and runs Django checks, migration-file checks, and tests. It currently does not deploy the application to Render.

# 11. Specification

See the [SkillPath SRS](<docs/Updated SkillPath SRS .pdf>) for the full requirements, architecture, data design, testing strategy, deployment plan, and future scope.


