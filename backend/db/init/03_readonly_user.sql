-- ============================================================
-- 03_readonly_user.sql  –  Create read-only user for the agent
-- ============================================================

-- Create the read only role
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'agent_reader') THEN
        CREATE ROLE agent_reader WITH LOGIN PASSWORD 'readonly_dev_only';
    END IF;
END $$;

-- Grant connect
GRANT CONNECT ON DATABASE analytics TO agent_reader;

-- Grant usage on public schema
GRANT USAGE ON SCHEMA public TO agent_reader;

-- Grant SELECT on all existing tables
GRANT SELECT ON ALL TABLES IN SCHEMA public TO agent_reader;

-- Grant SELECT on future tables too
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO agent_reader;

-- Explicitly deny any write operations
REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA public FROM agent_reader;
