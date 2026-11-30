"""Consistent SQLite backups, validation and non-overwriting offline restoration.

Uses SQLite's online backup API so committed WAL records are included.
No application imports; also works in the production image.
"""
import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile


def connect_readonly(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True, timeout=30)


def verify(path):
    with closing(connect_readonly(path)) as connection:
        if connection.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('SQLite integrity check failed')
        if connection.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('SQLite foreign key check failed')
        tables = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        if not {'users', 'applications'} <= set(tables):
            raise ValueError('Not an initialized Atlas database')


def copy_database(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if source == destination:
        raise ValueError('Source and destination must differ')
    # Exclusive publication prevents accidental overwrite of an existing database.
    if any(Path(str(destination) + suffix).exists() for suffix in ('', '-wal', '-shm')):
        raise ValueError('Destination or SQLite sidecars already exist; move them aside while Atlas is stopped')
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, staging = tempfile.mkstemp(prefix='.atlas-backup-', dir=destination.parent)
    os.close(fd)
    try:
        with closing(connect_readonly(source)) as original, closing(sqlite3.connect(staging)) as target:
            original.backup(target, pages=256, sleep=.1)
            # A portable snapshot must not depend on another WAL file.
            target.execute('PRAGMA journal_mode=DELETE')
        verify(staging)
        with open(staging, 'rb') as stream:
            os.fsync(stream.fileno())
        os.link(staging, destination)  # fails atomically if another backup won the name
        directory = os.open(destination.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(staging).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    backup = commands.add_parser('backup')
    backup.add_argument('--database', required=True)
    backup.add_argument('--output', required=True)
    restore = commands.add_parser('restore', help='Atlas MUST be stopped; destination must not exist')
    restore.add_argument('--backup', required=True)
    restore.add_argument('--database', required=True)
    check = commands.add_parser('verify')
    check.add_argument('--database', required=True)
    args = parser.parse_args()
    try:
        if args.command == 'verify':
            verify(args.database)
        elif args.command == 'backup':
            copy_database(args.database, args.output)
        else:
            verify(args.backup)
            copy_database(args.backup, args.database)
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(1, f'{error}\n')
    print(f'{args.command}: OK')


if __name__ == '__main__':
    main()
