-- Runs once when PostgreSQL initializes this project's new volume.
\getenv app_password AURAMEME_DB_PASSWORD
CREATE ROLE aurameme LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'app_password';
ALTER DATABASE aurameme_qa OWNER TO aurameme;
