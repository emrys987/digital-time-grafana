#!/bin/sh
set -eu

: "${GF_DATASOURCE_PASSWORD:?GF_DATASOURCE_PASSWORD is required}"
escaped_password=$(printf '%s' "$GF_DATASOURCE_PASSWORD" | sed "s/'/''/g")
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
CREATE ROLE grafana_reader LOGIN PASSWORD '${escaped_password}';
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO grafana_reader;
SQL

# Optional: the mood button service writes only to mood_entries with this role.
if [ -n "${MOOD_WRITER_PASSWORD:-}" ]; then
    escaped_mood=$(printf '%s' "$MOOD_WRITER_PASSWORD" | sed "s/'/''/g")
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
CREATE ROLE mood_writer LOGIN PASSWORD '${escaped_mood}';
SQL
fi

# Optional: the local ingestion API writes only allow-listed rows to activity_events and source_status.
if [ -n "${INGEST_WRITER_PASSWORD:-}" ]; then
    escaped_ingest=$(printf '%s' "$INGEST_WRITER_PASSWORD" | sed "s/'/''/g")
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
CREATE ROLE ingest_writer LOGIN PASSWORD '${escaped_ingest}';
SQL
fi
