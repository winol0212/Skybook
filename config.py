"""Database access for SkyBook.

Two modes:
- MySQL (original): set DB_HOST (and DB_PORT, DB_USER, DB_PASSWORD, DB_NAME)
  to use a real MySQL server.
- Demo (default): an embedded SQLite database seeded from flightbooking.sql,
  so the app runs anywhere (e.g. free hosting) with no database server.
  The small wrapper below mimics the mysql.connector calls the app makes
  (cursor(dictionary=True), %s placeholders, commit/rollback/close).
"""
import os
import re
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USE_MYSQL = bool(os.environ.get('DB_HOST'))

DB_CONFIG = {
    'host': os.environ.get('DB_HOST', '127.0.0.1'),
    'port': int(os.environ.get('DB_PORT', 3306)),
    'user': os.environ.get('DB_USER', 'root'),
    'password': os.environ.get('DB_PASSWORD', ''),
    'database': os.environ.get('DB_NAME', 'csce5350_grp5_flightbooking'),
    'connection_timeout': 5,
}

SQLITE_PATH = os.environ.get('SQLITE_PATH', os.path.join(BASE_DIR, 'skybook_demo.db'))


def _seed_sqlite(conn):
    with open(os.path.join(BASE_DIR, 'flightbooking.sql'), encoding='utf-8') as f:
        sql = f.read()
    sql = re.sub(r'(?im)^\s*use\s+`[^`]+`;\s*$', '', sql)
    sql = re.sub(r'(?m)^-{5,}.*$', '', sql)
    sql = sql.replace('INT PRIMARY KEY auto_increment',
                      'INTEGER PRIMARY KEY AUTOINCREMENT')
    conn.executescript(sql)
    # Sample flights have old dates; move them into the near future so the
    # demo always shows upcoming flights.
    rows = conn.execute('SELECT flight_id FROM Flight ORDER BY flight_id').fetchall()
    for i, (flight_id,) in enumerate(rows):
        conn.execute(
            "UPDATE Flight SET departure = datetime('now', ?), "
            "arrival = datetime('now', ?) WHERE flight_id = ?",
            (f'+{2 + i} days', f'+{2 + i} days', flight_id))
        conn.execute(
            "UPDATE Flight SET arrival = datetime(arrival, "
            "'+' || CAST(duration AS INTEGER) || ' hours') WHERE flight_id = ?",
            (flight_id,))
    conn.commit()


class _Cursor:
    def __init__(self, conn, dictionary=False):
        self._cur = conn.cursor()
        self._dictionary = dictionary

    def execute(self, query, params=None):
        self._cur.execute(query.replace('%s', '?'), params or ())
        return self

    def executemany(self, query, seq):
        self._cur.executemany(query.replace('%s', '?'), seq)
        return self

    def _wrap(self, row):
        if row is None or not self._dictionary:
            return row
        return {d[0]: row[i] for i, d in enumerate(self._cur.description)}

    def fetchone(self):
        return self._wrap(self._cur.fetchone())

    def fetchall(self):
        return [self._wrap(r) for r in self._cur.fetchall()]

    @property
    def lastrowid(self):
        return self._cur.lastrowid

    @property
    def rowcount(self):
        return self._cur.rowcount

    def close(self):
        self._cur.close()


class _Connection:
    def __init__(self, conn):
        self._conn = conn

    def cursor(self, dictionary=False, **_kwargs):
        return _Cursor(self._conn, dictionary)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def init_db():
    """Open and return a new database connection (callers close it)."""
    if USE_MYSQL:
        import mysql.connector
        return mysql.connector.connect(**DB_CONFIG)
    fresh = not os.path.exists(SQLITE_PATH)
    conn = sqlite3.connect(SQLITE_PATH)
    if fresh:
        _seed_sqlite(conn)
    return _Connection(conn)


def check_db():
    """Try to connect once and return (ok, message). Never raises."""
    try:
        conn = init_db()
        conn.close()
        return True, ("MySQL connection OK." if USE_MYSQL
                      else "Demo database (SQLite) ready.")
    except Exception as err:  # noqa: BLE001 - report, never raise
        return False, str(err)
