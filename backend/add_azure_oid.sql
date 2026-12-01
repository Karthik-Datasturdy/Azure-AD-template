-- Adds the azure_oid column to your users table: it stores each user's Microsoft id,
-- saved on their first Microsoft login. Run this once on your database (if you don't use Alembic).
--
-- Your users table is not called "users"?  Replace "users" with your table name
-- in the 2 lines below (and set the same name in USERS_TABLE in azure_sso.py).

-- PostgreSQL:
ALTER TABLE users ADD COLUMN IF NOT EXISTS azure_oid TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS users_azure_oid_key ON users (azure_oid) WHERE azure_oid IS NOT NULL;

-- SQL Server instead (filtered index):
--   ALTER TABLE users ADD azure_oid NVARCHAR(64) NULL;
--   CREATE UNIQUE INDEX users_azure_oid_key ON users (azure_oid) WHERE azure_oid IS NOT NULL;
-- MySQL instead (NULLs are allowed to repeat in a unique index):
--   ALTER TABLE users ADD COLUMN azure_oid VARCHAR(64) NULL, ADD UNIQUE KEY users_azure_oid_key (azure_oid);
