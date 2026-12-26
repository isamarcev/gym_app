#!/bin/sh
# Consistent copies of the database: 7 daily and 4 weekly (Sunday).
#
#   backup.sh once    one copy now (before a migration, before an import)
#   backup.sh daily   a copy at every start and then each night at 03:30
#
# Connection comes from the standard PG* variables.
set -eu

DIR="${BACKUP_DIR:-/backups}"
KEEP_DAILY=7
KEEP_WEEKLY=4
umask 077

prune() { # prune <glob> <keep>
    # why ls: names carry the timestamp, so the order of names is the order of time
    ls -1 "$DIR"/$1 2>/dev/null | sort -r | tail -n +"$(($2 + 1))" | while read -r old; do
        rm -f "$old"
    done
}

copy() { # copy <kind>
    mkdir -p "$DIR"
    name="$DIR/$1-$(date +%Y%m%d-%H%M%S).dump"
    pg_dump --format=custom --no-owner --file="$name.part"
    # A dump that cannot be listed is not a backup.
    pg_restore --list "$name.part" >/dev/null
    mv "$name.part" "$name"
    echo "saved $name ($(wc -c <"$name") bytes)"
}

nightly() {
    copy daily
    if [ "$(date +%u)" = 7 ]; then
        copy weekly
    fi
    prune 'daily-*.dump' "$KEEP_DAILY"
    prune 'weekly-*.dump' "$KEEP_WEEKLY"
}

case "${1:-once}" in
once)
    copy manual
    prune 'manual-*.dump' "$KEEP_DAILY"
    ;;
nightly)
    nightly
    ;;
daily)
    while true; do
        nightly || echo "BACKUP FAILED" >&2
        # busybox date has no "tomorrow 03:30", so count the seconds by hand
        # (a leading zero would read as an octal number, hence the 1 in front)
        now=$(((1$(date +%H) - 100) * 3600 + (1$(date +%M) - 100) * 60 + 1$(date +%S) - 100))
        target=$((3 * 3600 + 30 * 60))
        sleep $(((target - now + 86400 - 1) % 86400 + 1))
    done
    ;;
*)
    echo "usage: backup.sh once|nightly|daily" >&2
    exit 2
    ;;
esac
