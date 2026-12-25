# Generating the initial migration

This folder is intentionally empty. `env.py` is already wired to
`app.models` (every table in §11-§13 of the spec) and to `settings.DATABASE_URL`,
so the first migration should be generated with Alembic itself rather than
hand-written -- that's the standard, verifiable workflow and it's what
keeps this file in sync with the real SQLAlchemy models automatically:

```bash
cd backend
pip install -r requirements.txt
# make sure DATABASE_URL in .env points at a real, empty MySQL database
alembic revision --autogenerate -m "initial schema"
alembic upgrade head
```

For local development without touching Alembic at all, `python
scripts/seed_db.py` will call `Base.metadata.create_all()` and create every
table directly -- good enough until you need to evolve the schema, at
which point switch to `alembic revision --autogenerate`.
