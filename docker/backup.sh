#!/bin/sh
# Saves the database, report PDFs and page pictures to /backups once a day.
# Runs in the "backup" container. `backup.sh once` makes one backup and stops.
set -eu
umask 077

backup() {
    name="$(date -u +%Y-%m-%dT%H-%M-%SZ)"
    part="/backups/.$name.part"
    rm -rf /backups/.*.part
    mkdir -p "$part"
    pg_dump --format=custom --file="$part/database.dump"
    # Reading the list back shows that the file is complete.
    pg_restore --list "$part/database.dump" > /dev/null
    tar -czf "$part/files.tar.gz" -C /storage reports screenshots
    # Only a finished backup gets its final name.
    mv "$part" "/backups/$name"
    echo "Backup $name saved"

    # Removed only after a new one succeeded, so a fault never eats up the old ones.
    find /backups -mindepth 1 -maxdepth 1 -type d -name '20*Z' -mtime "+${BACKUP_KEEP_DAYS:-14}" \
        -exec rm -rf {} +
}

if [ "${1:-}" = once ]; then
    backup
    exit
fi

while true; do
    # In a process of its own, because `set -e` does not work inside an `if`.
    if sh "$0" once; then
        sleep 86400
    else
        echo "Backup failed, trying again in 10 minutes" >&2
        sleep 600
    fi
done
