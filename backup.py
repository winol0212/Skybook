"""Neon (Postgres) backup for SkyBook's SQLite-primary demo database.

SQLite stays the PRIMARY database in demo/default mode: every read and
write in the app goes to the local SQLite file exactly as before. Neon is
only a backup copy so demo data (bookings, users, admin edits) can survive
a host restart/redeploy that wipes the local disk (e.g. Render free tier).

Behaviour:
- Disabled unless NEON_DATABASE_URL (or BACKUP_DATABASE_URL) is set.
  With neither set the app behaves exactly as it did before this module.
- Skipped entirely in MySQL mode (DB_HOST set): MySQL is already an
  external, persistent database, so there is no local SQLite file to
  snapshot.
- Restore on boot: if the local SQLite file is missing/empty/fresh and a
  snapshot exists in Neon, it is restored BEFORE seeding, so the demo
  seed never overwrites restored data. An existing local database with
  data is never overwritten.
- Backup after writes: config schedules a debounced background snapshot
  after each commit (coalesced, daemon thread). It never blocks or fails
  a request; any Neon/network error is logged and swallowed.
- Manual backup: admin-only POST /admin/backup/neon, status at
  GET /admin/backup/status, or CLI:  python -m backup backup|status
  (python -m backup restore restores only into a missing/empty DB;
  --force is an explicit local override).

Snapshots are stored as a single BYTEA blob (a consistent copy made with
SQLite's online backup API) in table ``skybook_sqlite_backup`` with a
timestamp, SHA-256 checksum and size. The last few snapshots are kept.
No credentials are hardcoded; the connection string comes only from the
environment.
"""
import hashlib
import logging
import os
import sqlite3
import tempfile
import threading
from datetime import datetime, timezone

log = logging.getLogger('skybook.backup')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TABLE = 'skybook_sqlite_backup'
KEEP_SNAPSHOTS = 5

_lock = threading.Lock()
_timer = None
_restore_checked = False


def _sqlite_path():
    return os.environ.get('SQLITE_PATH', os.path.join(BASE_DIR, 'skybook_demo.db'))


def backup_url():
    """Neon/Postgres connection string from the environment, or ''."""
    return (os.environ.get('NEON_DATABASE_URL')
            or os.environ.get('BACKUP_DATABASE_URL') or '').strip()


def use_mysql():
    return bool(os.environ.get('DB_HOST'))


def is_enabled():
    """True only in SQLite mode with a backup URL configured."""
    return bool(backup_url()) and not use_mysql()


def _debounce_seconds():
    try:
        return max(0.0, float(os.environ.get('BACKUP_DEBOUNCE_SECONDS', '5')))
    except ValueError:
        return 5.0


def _connect_pg():
    """Open a Postgres connection. psycopg is imported lazily so the app
    runs unchanged (and needs no Postgres driver at import time) when no
    backup URL is configured. Tests may monkeypatch this function."""
    import psycopg  # psycopg[binary]: maintained driver, binary wheels

    url = backup_url()
    if url.startswith('postgres://'):
        url = 'postgresql://' + url[len('postgres://'):]
    return psycopg.connect(url, connect_timeout=5)


def _ensure_table(cur):
    cur.execute(
        f'CREATE TABLE IF NOT EXISTS {TABLE} ('
        'id BIGSERIAL PRIMARY KEY, '
        'created_at TIMESTAMPTZ NOT NULL DEFAULT now(), '
        'checksum TEXT NOT NULL, '
        'size_bytes BIGINT NOT NULL, '
        'source TEXT, '
        'sqlite_blob BYTEA NOT NULL)')


def _snapshot_bytes(path=None):
    """Consistent copy of the SQLite file via the online backup API."""
    path = path or _sqlite_path()
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return None
    src = sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=10)
    try:
        fd, tmp = tempfile.mkstemp(suffix='.db', prefix='skybook-snap-')
        os.close(fd)
        try:
            dst = sqlite3.connect(tmp)
            try:
                src.backup(dst)
            finally:
                dst.close()
            with open(tmp, 'rb') as f:
                return f.read()
        finally:
            os.unlink(tmp)
    finally:
        src.close()


def backup_now(reason='manual'):
    """Snapshot the SQLite file to Neon. Never raises.

    Returns a dict: {ok, skipped, message, checksum?, size_bytes?}.
    """
    if use_mysql():
        return {'ok': False, 'skipped': True,
                'message': 'MySQL mode: Neon backup skipped (MySQL is '
                           'already external/persistent).'}
    if not backup_url():
        return {'ok': False, 'skipped': True,
                'message': 'NEON_DATABASE_URL not set: backup disabled, '
                           'SQLite remains primary.'}
    try:
        blob = _snapshot_bytes()
        if not blob:
            return {'ok': False, 'skipped': True,
                    'message': 'No local SQLite database to back up yet.'}
        checksum = hashlib.sha256(blob).hexdigest()
        conn = _connect_pg()
        try:
            with conn.cursor() as cur:
                _ensure_table(cur)
                cur.execute(
                    f'SELECT checksum FROM {TABLE} ORDER BY id DESC LIMIT 1')
                row = cur.fetchone()
                if row and row[0] == checksum:
                    conn.commit()
                    return {'ok': True, 'skipped': True, 'checksum': checksum,
                            'size_bytes': len(blob),
                            'message': 'Snapshot unchanged since last backup.'}
                cur.execute(
                    f'INSERT INTO {TABLE} (created_at, checksum, size_bytes, '
                    'source, sqlite_blob) VALUES (%s, %s, %s, %s, %s)',
                    (datetime.now(timezone.utc), checksum, len(blob),
                     str(reason)[:100], blob))
                cur.execute(
                    f'DELETE FROM {TABLE} WHERE id NOT IN '
                    f'(SELECT id FROM {TABLE} ORDER BY id DESC LIMIT %s)',
                    (KEEP_SNAPSHOTS,))
            conn.commit()
        finally:
            conn.close()
        log.info('Neon backup saved (%d bytes, sha256 %s…)', len(blob),
                 checksum[:12])
        return {'ok': True, 'skipped': False, 'checksum': checksum,
                'size_bytes': len(blob),
                'message': 'SQLite snapshot saved to Neon backup.'}
    except Exception as err:  # noqa: BLE001 - backup must never break the app
        log.warning('Neon backup failed (app unaffected): %s', err)
        return {'ok': False, 'skipped': False,
                'message': f'Backup failed (app unaffected): {err}'}


def _local_db_has_data(path):
    """True if the local file exists and holds seeded/app data."""
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return False
    try:
        conn = sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=5)
        try:
            tables = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            if not tables:
                return False
            for table in ('Flight', 'Users'):
                if table in tables:
                    count = conn.execute(
                        f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                    if count:
                        return True
            return False
        finally:
            conn.close()
    except Exception:
        return False


def _valid_sqlite_blob(blob):
    if not blob or not blob.startswith(b'SQLite format 3\x00'):
        return False
    fd, tmp = tempfile.mkstemp(suffix='.db', prefix='skybook-check-')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(blob)
        conn = sqlite3.connect(f'file:{tmp}?mode=ro', uri=True, timeout=5)
        try:
            ok = conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
            tables = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            return ok and bool(tables & {'Flight', 'Users'})
        finally:
            conn.close()
    except Exception:
        return False
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def restore_if_needed(force=False):
    """Restore the latest Neon snapshot into a missing/empty local DB.

    Never overwrites a local database that already has data (unless
    force=True, CLI-only). Never raises. Returns a result dict.
    """
    if use_mysql():
        return {'ok': False, 'skipped': True, 'restored': False,
                'message': 'MySQL mode: restore skipped.'}
    if not backup_url():
        return {'ok': False, 'skipped': True, 'restored': False,
                'message': 'NEON_DATABASE_URL not set: restore disabled.'}
    path = _sqlite_path()
    if not force and _local_db_has_data(path):
        return {'ok': True, 'skipped': True, 'restored': False,
                'message': 'Local SQLite already has data; not overwritten.'}
    try:
        conn = _connect_pg()
        try:
            with conn.cursor() as cur:
                _ensure_table(cur)
                cur.execute(
                    f'SELECT created_at, checksum, sqlite_blob FROM {TABLE} '
                    'ORDER BY id DESC LIMIT 1')
                row = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
        if not row:
            return {'ok': True, 'skipped': True, 'restored': False,
                    'message': 'No Neon snapshot yet; demo seed will run.'}
        _created_at, checksum, blob = row[0], row[1], bytes(row[2])
        if hashlib.sha256(blob).hexdigest() != checksum:
            return {'ok': False, 'skipped': False, 'restored': False,
                    'message': 'Neon snapshot checksum mismatch; not restored.'}
        if not _valid_sqlite_blob(blob):
            return {'ok': False, 'skipped': False, 'restored': False,
                    'message': 'Neon snapshot is not a valid SkyBook SQLite '
                               'database; not restored.'}
        directory = os.path.dirname(os.path.abspath(path))
        os.makedirs(directory, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=directory, suffix='.restore-tmp')
        try:
            with os.fdopen(fd, 'wb') as f:
                f.write(blob)
            os.replace(tmp, path)  # atomic on the same filesystem
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        # Stale WAL/journal sidecars must not be replayed over the restore.
        for suffix in ('-wal', '-shm', '-journal'):
            try:
                os.unlink(path + suffix)
            except OSError:
                pass
        log.info('Restored SQLite database from Neon snapshot (%d bytes).',
                 len(blob))
        return {'ok': True, 'skipped': False, 'restored': True,
                'checksum': checksum, 'size_bytes': len(blob),
                'message': 'Restored local SQLite from Neon backup.'}
    except Exception as err:  # noqa: BLE001 - boot must never fail on backup
        log.warning('Neon restore failed (seeding instead): %s', err)
        return {'ok': False, 'skipped': False, 'restored': False,
                'message': f'Restore failed (seeding instead): {err}'}


def restore_on_boot():
    """Run restore_if_needed() at most once per process. Never raises."""
    global _restore_checked
    with _lock:
        if _restore_checked:
            return {'ok': True, 'skipped': True, 'restored': False,
                    'message': 'Restore already checked this process.'}
        _restore_checked = True
    if not is_enabled():
        return {'ok': False, 'skipped': True, 'restored': False,
                'message': 'Backup disabled or MySQL mode.'}
    return restore_if_needed()


def schedule_backup(reason='write'):
    """Debounced background backup after a write. Never blocks/raises."""
    global _timer
    if not is_enabled():
        return False
    try:
        with _lock:
            if _timer is not None:
                _timer.cancel()
            _timer = threading.Timer(_debounce_seconds(), _run_scheduled,
                                     args=(reason,))
            _timer.daemon = True
            _timer.start()
        return True
    except Exception as err:  # noqa: BLE001
        log.warning('Could not schedule Neon backup: %s', err)
        return False


def _run_scheduled(reason):
    global _timer
    with _lock:
        _timer = None
    backup_now(reason=reason)


def backup_status():
    """Status for the admin endpoint / CLI. Never raises, never leaks URL."""
    status = {'enabled': is_enabled(), 'mysql_mode': use_mysql(),
              'url_configured': bool(backup_url()),
              'sqlite_primary': not use_mysql(), 'latest': None}
    if not status['enabled']:
        status['message'] = ('MySQL mode: Neon backup skipped.' if use_mysql()
                             else 'NEON_DATABASE_URL not set: SQLite only.')
        return status
    try:
        conn = _connect_pg()
        try:
            with conn.cursor() as cur:
                _ensure_table(cur)
                cur.execute(
                    f'SELECT created_at, checksum, size_bytes, source '
                    f'FROM {TABLE} ORDER BY id DESC LIMIT 1')
                row = cur.fetchone()
            conn.commit()
        finally:
            conn.close()
        if row:
            status['latest'] = {
                'created_at': row[0].isoformat() if hasattr(row[0], 'isoformat')
                else str(row[0]),
                'checksum': row[1], 'size_bytes': row[2], 'source': row[3]}
            status['message'] = 'Neon backup configured; latest snapshot below.'
        else:
            status['message'] = ('Neon backup configured; no snapshot yet '
                                 '(one is taken after the next write, or use '
                                 'the manual backup).')
    except Exception as err:  # noqa: BLE001
        status['message'] = f'Neon backup unreachable (app unaffected): {err}'
    return status


def _main(argv=None):
    import argparse
    import json

    parser = argparse.ArgumentParser(
        description='SkyBook SQLite -> Neon backup (SQLite stays primary).')
    parser.add_argument('command', choices=('backup', 'restore', 'status'))
    parser.add_argument('--force', action='store_true',
                        help='restore only: overwrite even a non-empty local DB')
    args = parser.parse_args(argv)
    if args.command == 'backup':
        result = backup_now(reason='cli')
    elif args.command == 'restore':
        result = restore_if_needed(force=args.force)
    else:
        result = backup_status()
    print(json.dumps(result, indent=2, default=str))
    return 0 if result.get('ok') or result.get('skipped') else 1


if __name__ == '__main__':
    raise SystemExit(_main())
