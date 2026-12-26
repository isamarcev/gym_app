#!/bin/sh
# Run on your own computer: takes the newest copy from the server, encrypts it
# on the way to the disk and keeps the last 11 files.
#
#   GYMLOG_SSH=deploy@server ./pull-backup.sh ~/Backups/gymlog
#
# The passphrase is asked by openssl, or read from the file in GYMLOG_PASS_FILE.
# Decrypt: openssl enc -d -aes-256-cbc -pbkdf2 -in FILE.enc -out FILE.dump
set -eu

host="${GYMLOG_SSH:?set GYMLOG_SSH=user@server}"
stack="${GYMLOG_REMOTE_DIR:-/opt/gymlog}"
dir="${1:?usage: pull-backup.sh <local folder>}"
umask 077
mkdir -p "$dir"

# The copies belong to root on the server, so they are read through the container.
remote() { ssh "$host" "cd $stack && docker compose exec -T backup sh -c '$1'"; }

latest=$(remote "ls -1 /backups" | grep "\.dump$" | sort -t- -k2 | tail -n 1)
[ -n "$latest" ] || { echo "no copies on the server" >&2; exit 1; }
out="$dir/$latest.enc"
[ ! -e "$out" ] || { echo "already here: $out"; exit 0; }

tmp="$dir/.$latest"
trap 'rm -f "$tmp" "$out.part"' EXIT
remote "cat /backups/$latest" >"$tmp"
if [ -n "${GYMLOG_PASS_FILE:-}" ]; then
    openssl enc -aes-256-cbc -pbkdf2 -salt -pass "file:$GYMLOG_PASS_FILE" -in "$tmp" -out "$out.part"
else
    openssl enc -aes-256-cbc -pbkdf2 -salt -in "$tmp" -out "$out.part"
fi
mv "$out.part" "$out"
ls -1 "$dir"/*.enc | sort -t- -k2 -r | tail -n +12 | while read -r old; do rm -f "$old"; done
echo "saved $out"
