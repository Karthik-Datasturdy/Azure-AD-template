-- Adds the column that stores each user's Microsoft id (saved on their first Microsoft login).
-- PostgreSQL. Change "users" if your table has another name.
ALTER TABLE users ADD COLUMN IF NOT EXISTS azure_oid TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS users_azure_oid_key ON users (azure_oid) WHERE azure_oid IS NOT NULL;
