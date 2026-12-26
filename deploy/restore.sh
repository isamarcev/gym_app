#!/bin/sh
# Restore a copy into a NEW database next to the live one and count its content.
# The live database is never touched: switching is a separate, deliberate step
# (deploy/README.md, "Відновлення").
#
#   restore.sh /backups/daily-20261226-033000.dump [new_database_name]
set -eu

file="${1:?usage: restore.sh <file.dump> [database]}"
target="${2:-gymlog_restored_$(date +%Y%m%d_%H%M%S)}"

counts() {
    psql --dbname="$1" --no-align --tuples-only --command="
        SELECT 'sessions ' || count(*) FROM sessions
        UNION ALL SELECT 'done sets ' || count(*) FROM set_entries WHERE status = 'done'
        UNION ALL SELECT 'programs ' || count(*) FROM programs
        UNION ALL SELECT 'measurements ' || count(*) FROM measurements
        UNION ALL SELECT 'schema ' || version_num FROM alembic_version
        ORDER BY 1"
}

createdb "$target"
pg_restore --no-owner --exit-on-error --single-transaction --dbname="$target" "$file"

echo "restored into $target:"
counts "$target"
echo "live database ${PGDATABASE}:"
counts "$PGDATABASE" || echo "not readable"
