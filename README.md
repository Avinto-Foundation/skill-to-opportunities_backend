# Skill-to-Opportunities: Backend

## Project summary
Django REST API for a platform where students turn project work into a skills portfolio and find internships and entry-level openings. Candidates link skills to projects as evidence, employers post openings, and the API will compute an explainable match score. This repository is the backend; the React frontend is in `skill-to-opportunities_frontend`.

Done so far: project setup, PostgreSQL connection, custom user model with roles (candidate, employer, admin), register, login, token refresh, current user, role permission classes, Swagger docs and tests.

## Tech stack
Django 5.1, Django REST Framework, SimpleJWT (token login), PostgreSQL, drf-spectacular (Swagger / OpenAPI), pytest and pytest-django.

## Setup steps
1. Install Python 3.12 and PostgreSQL.
2. Create the database: `createdb skill_to_opportunities` (or create it in pgAdmin).
3. Create and activate a virtual environment:
   - Windows: `python -m venv venv` then `venv\Scripts\activate`
   - macOS/Linux: `python3 -m venv venv` then `source venv/bin/activate`
4. Install dependencies: `pip install -r requirements.txt`
5. Copy `.env.example` to `.env` and fill in your values.
6. Apply migrations: `python manage.py migrate`
7. Create an admin: `python manage.py createsuperuser`

## Environment variables
| Variable | Meaning |
|---|---|
| DJANGO_SECRET_KEY | Secret key. Use a long random string |
| DJANGO_DEBUG | `True` for development |
| DJANGO_ALLOWED_HOSTS | Comma-separated hosts |
| DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT | PostgreSQL connection |
| CORS_ALLOWED_ORIGINS | Frontend URL, for example `http://localhost:5173` |
| USE_SQLITE | `1` runs on SQLite for quick tests without PostgreSQL |

## How to run
`python manage.py runserver` then open:
- Swagger documentation: http://localhost:8000/api/docs/
- Django admin: http://localhost:8000/admin/

## How to test
`pytest`

To run tests without PostgreSQL: set `USE_SQLITE=1` (Windows PowerShell: `$env:USE_SQLITE=1`).

## Candidate and employer profile additions
- Candidate profiles include an introduction, education, skills, projects, a profile picture and a PDF CV.
- Candidate profiles and uploaded files are private. A candidate can access their own information; only verified employers can browse all candidate profiles and view/download their pictures and CVs.
- The legacy `is_public` database field is retained for compatibility but does not make a candidate profile public.
- Profile pictures accept JPG, PNG or WEBP up to 5 MB. CV uploads accept PDF files up to 10 MB.
- Uploaded files are stored under `private_media/` and streamed through authenticated API endpoints. Do not configure a web server to expose `private_media/` directly.
- Employer profiles include the company details and hiring contact's name, title, role description, email and phone. Candidates can view verified company profiles.

## Additional API endpoints
| Method | Endpoint | Purpose |
|---|---|---|
| GET / PATCH | /api/profiles/me/ | Get or edit my candidate introduction, education and skills |
| POST / DELETE | /api/profiles/me/photo/ | Upload, replace or remove my profile picture |
| POST / DELETE | /api/profiles/me/cv/ | Upload, replace or remove my PDF CV |
| GET | /api/profiles/ | Browse all candidates (verified employers only; supports `search` and `skill`) |
| GET | /api/profiles/<id>/ | View a candidate profile (owner or verified employer) |
| GET | /api/profiles/<id>/photo/ | View a protected candidate profile picture |
| GET | /api/profiles/<id>/cv/ | Download a protected candidate CV |
| GET / PATCH | /api/employers/me/ | Get or edit my company and hiring contact profile |
| GET | /api/employers/verified/<id>/ | View a verified company profile (candidates only) |

## API (authentication)
| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/auth/register/ | Register as candidate or employer |
| POST | /api/auth/login/ | Log in with email and password |
| POST | /api/auth/refresh/ | New access token |
| GET | /api/auth/me/ | Logged-in user details |

## Git workflow
Never commit to `main`. Work on branches such as `neha/feat/auth`, open a pull request with a clear description, add a label, and write `Closes #<issue>` in the description.
