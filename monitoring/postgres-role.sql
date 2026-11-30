\set ON_ERROR_STOP on
\getenv role_password AURAMEME_MONITOR_DB_PASSWORD
SELECT current_database() = 'aurameme_qa'
   AND current_user = 'postgres'
   AND :'role_password' ~ '^[0-9a-f]{64}$' AS ready \gset
\if :ready
BEGIN;
CREATE ROLE aurameme_monitor LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 2 PASSWORD :'role_password';
ALTER ROLE aurameme_monitor IN DATABASE aurameme_qa SET default_transaction_read_only = on;
ALTER ROLE aurameme_monitor IN DATABASE aurameme_qa SET statement_timeout = '2s';
GRANT CONNECT ON DATABASE aurameme_qa TO aurameme_monitor;
COMMIT;
\else
\echo 'Expected aurameme_qa, the cluster administrator, and a 64-character hexadecimal monitoring password.'
SELECT 1/0;
\endif
