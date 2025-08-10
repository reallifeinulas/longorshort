-- LongOrShort Database Initialization Script
-- This script initializes the database with TimescaleDB extensions

-- Enable TimescaleDB extension
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- Create application user if not exists
DO
$do$
BEGIN
   IF NOT EXISTS (
      SELECT FROM pg_catalog.pg_roles
      WHERE  rolname = 'longorshort_app') THEN

      CREATE ROLE longorshort_app LOGIN PASSWORD 'app_password';
   END IF;
END
$do$;

-- Grant permissions
GRANT USAGE ON SCHEMA public TO longorshort_app;
GRANT CREATE ON SCHEMA public TO longorshort_app;

-- Create initial tables will be handled by the application
-- This script only sets up the basic database structure

-- Add some useful extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_stat_statements";

-- Set timezone
SET timezone = 'UTC';

-- Create a health check function
CREATE OR REPLACE FUNCTION health_check() 
RETURNS TEXT AS $$
BEGIN
    RETURN 'Database is healthy at ' || NOW()::TEXT;
END;
$$ LANGUAGE plpgsql;
