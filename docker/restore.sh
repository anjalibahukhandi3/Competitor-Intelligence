#!/bin/sh
# Puts a backup back: replaces the database, and adds the files to those that are there.
# Stop web, worker and beat first. Usage: restore.sh 2027-01-02T03-00-00Z
set -eu

from="/backups/${1:?Name the backup to restore, one of: $(ls /backups)}"
pg_restore --list "$from/database.dump" > /dev/null
gzip -t "$from/files.tar.gz"

# All or nothing: a failure leaves the present database as it was.
pg_restore --clean --if-exists --no-owner --single-transaction --exit-on-error \
    --dbname="$PGDATABASE" "$from/database.dump"
tar -xzf "$from/files.tar.gz" -C /storage
echo "Restored $1"
