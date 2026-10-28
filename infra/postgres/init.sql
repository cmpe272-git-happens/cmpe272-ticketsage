-- Runs once, the first time the database volume is created.
-- Alembic migrations should also run CREATE EXTENSION IF NOT EXISTS vector,
-- so CI and AWS databases get it too.
CREATE EXTENSION IF NOT EXISTS vector;
