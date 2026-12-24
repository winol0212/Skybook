"""Database access for SkyBook.

Two modes:
- MySQL (original): set DB_HOST (and DB_PORT, DB_USER, DB_PASSWORD, DB_NAME).
- Demo (default): embedded SQLite seeded from flightbooking.sql, so the app
  runs anywhere (e.g. free hosting) with no database server. The wrapper
  mimics the mysql.connector calls the app makes (cursor(dictionary=True),
  %s placeholders, commit/rollback/close).

On first use per process an idempotent migration runs in both modes: adds
missing columns, backfills PNR/status/airport codes, recomputes loyalty
tiers from points, refreshes stale demo flight dates into the near future,
converts a persisted old (non-Indian) seed to the Indian route network and
fills rich demo data (rich_seed.py: 24 users, 90 extra past/upcoming
flights, ~180 tickets/payments) without duplicating or overwriting user
changes. Managed flight dates are re-based relative to today (IST) on each
boot so search always has upcoming flights and history always has past
ones. All flight times are Asia/Kolkata wall times. Safe to run
repeatedly; never raises.

SQLite remains PRIMARY in demo mode. If NEON_DATABASE_URL (or
BACKUP_DATABASE_URL) is set, backup.py keeps a snapshot of the SQLite
file in Neon (Postgres) and restores it on boot only when the local file
is missing/empty, before seeding. In MySQL mode the Neon backup is
skipped (MySQL is already external). Without the env var, behaviour is
unchanged.
"""
import hashlib
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USE_MYSQL = bool(os.environ.get('DB_HOST'))
DB_CONFIG = {
    'host': os.environ.get('DB_HOST', '127.0.0.1'),
    'port': int(os.environ.get('DB_PORT', 3306)),
    'user': os.environ.get('DB_USER', 'root'),
    'password': os.environ.get('DB_PASSWORD', ''),
    'database': os.environ.get('DB_NAME', 'skybook'),
    'connection_timeout': 5,
}
SQLITE_PATH = os.environ.get('SQLITE_PATH', os.path.join(BASE_DIR, 'skybook_demo.db'))

CITY_CODES = {
    'Mumbai': 'BOM', 'Delhi': 'DEL', 'Bengaluru': 'BLR', 'Chennai': 'MAA',
    'Mangaluru': 'IXE', 'Hyderabad': 'HYD', 'Goa': 'GOI', 'Kochi': 'COK',
    'Pune': 'PNQ', 'Kolkata': 'CCU', 'Ahmedabad': 'AMD', 'Jaipur': 'JAI',
    'Lucknow': 'LKO', 'Thiruvananthapuram': 'TRV', 'Coimbatore': 'CJB',
    'Indore': 'IDR', 'Guwahati': 'GAU', 'Bhubaneswar': 'BBI',
    'Chandigarh': 'IXC', 'Nagpur': 'NAG',
}
AIRLINE_PREFIX = {'IndiGo': '6E', 'Air India': 'AI', 'Air India Express': 'IX',
                  'Akasa Air': 'QP', 'SpiceJet': 'SG'}
AIRLINE_SEATS = {'IndiGo': 180, 'Air India': 168, 'Air India Express': 174,
                 'Akasa Air': 186, 'SpiceJet': 186}
OLD_SEED_CITIES = {'New York', 'Los Angeles', 'Chicago', 'Houston', 'Phoenix',
                   'Philadelphia', 'San Antonio', 'San Diego', 'Dallas', 'San Jose'}

# (source, destination, airline, depart time, duration h, price INR, status, stops)
INDIAN_ROUTES = [
    ('Mumbai', 'Delhi', 'IndiGo', '06:10', 2.17, 5499, 'Scheduled', 0),
    ('Delhi', 'Mumbai', 'Air India', '09:30', 2.25, 5999, 'Scheduled', 0),
    ('Bengaluru', 'Chennai', 'IndiGo', '07:05', 1.08, 3299, 'Scheduled', 0),
    ('Chennai', 'Bengaluru', 'Akasa Air', '18:40', 1.08, 3499, 'Scheduled', 0),
    ('Mangaluru', 'Bengaluru', 'IndiGo', '08:20', 1.17, 2899, 'Scheduled', 0),
    ('Bengaluru', 'Mangaluru', 'Air India Express', '20:15', 1.17, 3099, 'Scheduled', 0),
    ('Delhi', 'Hyderabad', 'SpiceJet', '11:45', 2.17, 5199, 'Scheduled', 0),
    ('Hyderabad', 'Delhi', 'IndiGo', '06:55', 2.17, 5399, 'Scheduled', 0),
    ('Mumbai', 'Bengaluru', 'Air India', '13:20', 1.75, 4799, 'Scheduled', 0),
    ('Bengaluru', 'Mumbai', 'IndiGo', '17:30', 1.75, 4999, 'Scheduled', 0),
    ('Delhi', 'Bengaluru', 'Akasa Air', '05:50', 2.83, 6499, 'Scheduled', 0),
    ('Bengaluru', 'Delhi', 'Air India', '21:05', 2.83, 6799, 'Scheduled', 0),
    ('Mumbai', 'Goa', 'IndiGo', '10:10', 1.17, 3599, 'Scheduled', 0),
    ('Goa', 'Mumbai', 'SpiceJet', '19:25', 1.17, 3799, 'Scheduled', 0),
    ('Kochi', 'Bengaluru', 'IndiGo', '06:30', 1.25, 3199, 'Scheduled', 0),
    ('Hyderabad', 'Chennai', 'Air India Express', '14:05', 1.25, 3399, 'Scheduled', 0),
    ('Pune', 'Delhi', 'IndiGo', '07:45', 2.08, 5299, 'Scheduled', 0),
    ('Kolkata', 'Delhi', 'Air India', '08:55', 2.42, 5799, 'Scheduled', 0),
    ('Delhi', 'Kolkata', 'IndiGo', '16:20', 2.42, 5599, 'Scheduled', 0),
    ('Ahmedabad', 'Mumbai', 'Akasa Air', '09:15', 1.25, 2999, 'Scheduled', 0),
    ('Mangaluru', 'Mumbai', 'Air India Express', '12:40', 1.50, 4299, 'Delayed', 0),
    ('Mumbai', 'Mangaluru', 'IndiGo', '15:35', 1.50, 4499, 'Cancelled', 0),
    ('Chennai', 'Delhi', 'SpiceJet', '06:05', 2.75, 6299, 'Scheduled', 1),
    ('Delhi', 'Chennai', 'IndiGo', '19:50', 2.75, 6199, 'Scheduled', 1),
    ('Mumbai', 'Delhi', 'Air India', '18:45', 2.17, 5799, 'Scheduled', 0),
    ('Bengaluru', 'Chennai', 'Akasa Air', '19:10', 1.08, 3199, 'Scheduled', 0),
    ('Mangaluru', 'Bengaluru', 'Air India Express', '06:45', 1.17, 2699, 'Scheduled', 0),
    ('Delhi', 'Hyderabad', 'IndiGo', '18:05', 2.17, 5599, 'Scheduled', 0),
    ('Mumbai', 'Bengaluru', 'IndiGo', '07:20', 1.75, 4599, 'Scheduled', 0),
    ('Delhi', 'Mumbai', 'IndiGo', '20:40', 2.25, 5699, 'Scheduled', 0),
]

NEW_COLUMNS = {
    'Flight': [('source_code', 'VARCHAR(10)'), ('dest_code', 'VARCHAR(10)'),
               ('flight_no', 'VARCHAR(20)'), ('stops', 'INT DEFAULT 0'),
               ('seed_key', 'VARCHAR(50)')],
    'Ticket': [('pnr', 'VARCHAR(20)'), ('status', "VARCHAR(30) DEFAULT 'Booked'"),
               ('discount_applied', 'INT DEFAULT 0'), ('points_earned', 'INT DEFAULT 0'),
               ('points_redeemed', 'INT DEFAULT 0'), ('gate', 'VARCHAR(10)'),
               ('refund_amount', 'DECIMAL(10,2)'), ('passenger_name', 'VARCHAR(100)'),
               ('seed_key', 'VARCHAR(50)')],
    'Payment': [('seed_key', 'VARCHAR(50)')],
}
_schema_ready_for = set()


def tier_for_points(points):
    points = int(points or 0)
    if points >= 1500:
        return 'Platinum'
    if points >= 1000:
        return 'Gold'
    if points >= 500:
        return 'Silver'
    return 'Bronze'


IST = timezone(timedelta(hours=5, minutes=30), 'IST')


def now_ist():
    """Current Asia/Kolkata wall time as a naive datetime, matching how
    flight departure/arrival times are stored (IST wall times) even when
    the server itself runs in UTC (e.g. Render)."""
    return datetime.now(IST).replace(tzinfo=None)


def today_ist():
    return now_ist().date()


def occupancy_rate(flight_no, departure_dt=None, now=None):
    """Deterministic pseudo-occupancy % for a flight, so the demo cabin
    looks lived-in and load factors vary by flight (past flights fuller).
    Stable between page loads; real tickets add on top."""
    digest = hashlib.md5(f'skybook-rate-{flight_no}'.encode()).hexdigest()
    rate = 22 + int(digest[:6], 16) % 57  # 22-78%
    if departure_dt is not None and departure_dt < (now or now_ist()):
        rate = min(85, rate + 15)
    return rate


def pseudo_occupied(flight_no, label, departure_dt=None, now=None):
    rate = occupancy_rate(flight_no, departure_dt, now)
    try:
        row = int(str(label)[:-1])
    except (TypeError, ValueError):
        row = 99
    if row <= 2:  # Business cabin is emptier than Economy
        rate = int(rate * 0.55)
    digest = hashlib.md5(f'skybook-{flight_no}-{label}'.encode()).hexdigest()
    return int(digest[:6], 16) % 100 < rate


def _seed_sqlite(conn):
    with open(os.path.join(BASE_DIR, 'flightbooking.sql'), encoding='utf-8') as f:
        sql = f.read()
    sql = re.sub(r'(?im)^\s*use\s+`[^`]+`;\s*$', '', sql)
    sql = re.sub(r'(?m)^-{5,}.*$', '', sql)
    sql = sql.replace('INT PRIMARY KEY auto_increment', 'INTEGER PRIMARY KEY AUTOINCREMENT')
    conn.executescript(sql)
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
        # Debounced background Neon snapshot after writes (SQLite mode
        # only, and only when NEON_DATABASE_URL is set). Never blocks or
        # fails the request; see backup.py.
        try:
            import backup
            backup.schedule_backup(reason='write')
        except Exception:
            pass

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def _columns(cur, table):
    if USE_MYSQL:
        cur.execute("SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s", (table,))
        return {r[0].lower() for r in cur.fetchall()}
    cur.execute(f"PRAGMA table_info({table})")
    return {r[1].lower() for r in cur.fetchall()}


def _parse_dt(value):
    if isinstance(value, datetime):
        return value
    if not value:
        return None
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d'):
        try:
            return datetime.strptime(str(value).strip(), fmt)
        except ValueError:
            continue
    return None


def _convert_to_indian(cur, existing_ids):
    ignore = 'INSERT IGNORE' if USE_MYSQL else 'INSERT OR IGNORE'
    for i, (name, seats) in enumerate(AIRLINE_SEATS.items(), start=1):
        cur.execute(f"{ignore} INTO Airline (airline_id, name, seats) VALUES (%s,%s,%s)",
                    (100 + i, name, seats))
    for city in CITY_CODES:
        cur.execute(f"{ignore} INTO Cities (city) VALUES (%s)", (city,))
    airports = [
        ('Chhatrapati Shivaji Maharaj Intl', 'Mumbai', 'BOM'),
        ('Indira Gandhi Intl', 'Delhi', 'DEL'), ('Kempegowda Intl', 'Bengaluru', 'BLR'),
        ('Chennai Intl', 'Chennai', 'MAA'), ('Mangaluru Intl', 'Mangaluru', 'IXE'),
        ('Rajiv Gandhi Intl', 'Hyderabad', 'HYD'), ('Goa Intl (Dabolim)', 'Goa', 'GOI'),
        ('Cochin Intl', 'Kochi', 'COK'), ('Pune Airport', 'Pune', 'PNQ'),
        ('Netaji Subhas Chandra Bose Intl', 'Kolkata', 'CCU'),
        ('Sardar Vallabhbhai Patel Intl', 'Ahmedabad', 'AMD'),
    ]
    for i, (name, city, code) in enumerate(airports, start=1):
        cur.execute(f"{ignore} INTO Airport (airport_id, name, city, country, code) "
                    "VALUES (%s,%s,%s,'India',%s)", (100 + i, name, city, code))
    next_id = (max(existing_ids) + 1) if existing_ids else 1
    for idx, (src, dst, airline, dep_time, dur, price, status, stops) in enumerate(INDIAN_ROUTES):
        seats = AIRLINE_SEATS[airline]
        dep = f"2024-01-01 {dep_time}:00"
        arr = (datetime.strptime(dep, '%Y-%m-%d %H:%M:%S')
               + timedelta(minutes=int(dur * 60))).strftime('%Y-%m-%d %H:%M:%S')
        issue = '1 stop via Hyderabad' if stops else (
            'Delayed due to operational reasons' if status == 'Delayed' else None)
        values = (arr, dep, dst, src, airline, seats, dur, price, status, issue,
                  seats, 12, 12, 1, None, src, CITY_CODES[src], CITY_CODES[dst],
                  f"{AIRLINE_PREFIX[airline]}-{101 + idx}", stops)
        if idx < len(existing_ids):
            cur.execute(
                "UPDATE Flight SET arrival=%s, departure=%s, destination=%s, source=%s, "
                "airline=%s, seats=%s, duration=%s, price=%s, status=%s, issue=%s, "
                "last_seat=%s, bus_seats=%s, last_bus_seat=%s, admin_id=%s, airline_id=%s, "
                "city=%s, source_code=%s, dest_code=%s, flight_no=%s, stops=%s "
                "WHERE flight_id=%s", values + (existing_ids[idx],))
        else:
            cur.execute(
                "INSERT INTO Flight (flight_id, arrival, departure, destination, source, "
                "airline, seats, duration, price, status, issue, last_seat, bus_seats, "
                "last_bus_seat, admin_id, airline_id, city, source_code, dest_code, "
                "flight_no, stops) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,"
                "%s,%s,%s,%s,%s,%s)", (next_id,) + values)
            next_id += 1
    # Drop the old seed's reference data so dropdowns show only India.
    placeholders = ','.join(['%s'] * len(OLD_SEED_CITIES))
    cur.execute(f"DELETE FROM Airport WHERE city IN ({placeholders})",
                tuple(OLD_SEED_CITIES))
    cur.execute(f"DELETE FROM Cities WHERE city IN ({placeholders})",
                tuple(OLD_SEED_CITIES))
    cur.execute("DELETE FROM Airline WHERE name IN ('Air Blue','Sky High Airlines',"
                "'Jet Stream','Cloud Nine','Fly Away','Eagle Wings','Swift Air',"
                "'Oceanic Airlines','Vista Airlines','Nova Jet')")
    cur.execute("SELECT ticket_id, seat_no FROM Ticket")
    for tid, seat in cur.fetchall():
        if not re.fullmatch(r'\d{1,2}[A-F]', str(seat or '')):
            cur.execute("UPDATE Ticket SET seat_no=%s WHERE ticket_id=%s",
                        (f"{10 + (tid % 15)}{'ABCDEF'[tid % 6]}", tid))


def _ensure_schema(conn):
    key = 'mysql' if USE_MYSQL else os.path.abspath(SQLITE_PATH)
    if key in _schema_ready_for:
        return
    try:
        cur = conn.cursor()
        if USE_MYSQL:  # widen so Werkzeug password hashes fit
            for stmt in ("ALTER TABLE Users MODIFY password VARCHAR(255)",
                         "ALTER TABLE Admin MODIFY admin_pwd VARCHAR(255)"):
                try:
                    cur.execute(stmt)
                except Exception:
                    pass
        for table, cols in NEW_COLUMNS.items():
            existing = _columns(cur, table)
            for name, ddl in cols:
                if name.lower() not in existing:
                    try:
                        cur.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
                    except Exception:
                        pass
        conn.commit()
        cur.execute("SELECT flight_id, source FROM Flight ORDER BY flight_id")
        flights = cur.fetchall()
        old = [f for f in flights if f[1] in OLD_SEED_CITIES]
        if flights and len(old) >= max(1, len(flights) // 2):
            _convert_to_indian(cur, [f[0] for f in flights])
            conn.commit()
        cur.execute("SELECT flight_id, source, destination, airline, source_code, "
                    "dest_code, flight_no, stops FROM Flight")
        for fid, src, dst, airline, sc, dc, fno, stops in cur.fetchall():
            cur.execute("UPDATE Flight SET source_code=%s, dest_code=%s, flight_no=%s, "
                        "stops=%s WHERE flight_id=%s",
                        (sc or CITY_CODES.get(src, (src or '')[:3].upper()),
                         dc or CITY_CODES.get(dst, (dst or '')[:3].upper()),
                         fno or f"{AIRLINE_PREFIX.get(airline, 'SB')}-{100 + fid}",
                         stops or 0, fid))
        now = now_ist()
        cur.execute("SELECT flight_id, departure, duration FROM Flight "
                    "WHERE seed_key IS NULL ORDER BY flight_id")
        stale = 0
        for fid, dep, duration in cur.fetchall():
            dep_dt = _parse_dt(dep)
            if dep_dt is None or dep_dt < now:
                base = now + timedelta(days=1 + (stale % 14))
                stale += 1
                if dep_dt is not None:
                    base = base.replace(hour=dep_dt.hour, minute=dep_dt.minute,
                                        second=0, microsecond=0)
                arr = base + timedelta(minutes=int(float(duration or 2) * 60))
                cur.execute("UPDATE Flight SET departure=%s, arrival=%s WHERE flight_id=%s",
                            (base.strftime('%Y-%m-%d %H:%M:%S'),
                             arr.strftime('%Y-%m-%d %H:%M:%S'), fid))
        cur.execute("SELECT ticket_id, pnr, status FROM Ticket")
        for tid, pnr, status in cur.fetchall():
            cur.execute("UPDATE Ticket SET pnr=%s, status=%s, "
                        "discount_applied=COALESCE(discount_applied,0), "
                        "points_earned=COALESCE(points_earned,0), "
                        "points_redeemed=COALESCE(points_redeemed,0) WHERE ticket_id=%s",
                        (pnr or f"SB{1000 + tid}", status or 'Booked', tid))
        cur.execute("SELECT loyalty_id, points FROM LoyaltyProgram")
        for lid, points in cur.fetchall():
            cur.execute("UPDATE LoyaltyProgram SET tier_level=%s WHERE loyalty_id=%s",
                        (tier_for_points(points), lid))
        # Rich demo fill (users/flights/tickets/payments). Idempotent:
        # inserts only missing seed_key/email rows and re-dates managed
        # flights relative to today IST; never resets bookings, points
        # or passwords. Runs in MySQL mode too (Neon backup is the only
        # SQLite-only part, and it is skipped for MySQL as before).
        from rich_seed import seed_rich_data
        seed_rich_data(cur, now=now_ist(), city_codes=CITY_CODES,
                       airline_seats=AIRLINE_SEATS,
                       airline_prefix=AIRLINE_PREFIX,
                       tier_for_points=tier_for_points,
                       pseudo_occupied=pseudo_occupied)
        conn.commit()
        cur.close()
    except Exception as err:  # noqa: BLE001 - demo must still boot
        print(f'SkyBook schema/seed warning: {err}')
        try:
            conn.rollback()
        except Exception:
            pass
    _schema_ready_for.add(key)


def init_db():
    """Open and return a new database connection (callers close it)."""
    if USE_MYSQL:
        import mysql.connector
        conn = mysql.connector.connect(**DB_CONFIG)
        _ensure_schema(conn)
        return conn
    # Restore from Neon first (missing/empty local DB only, never
    # overwrites existing data), so seeding cannot clobber a restore.
    # No-op when NEON_DATABASE_URL is unset. Never raises.
    try:
        import backup
        backup.restore_on_boot()
    except Exception:
        pass
    raw = sqlite3.connect(SQLITE_PATH, timeout=10)
    has_tables = raw.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table'"
    ).fetchone()[0]
    if not has_tables:
        _seed_sqlite(raw)
    conn = _Connection(raw)
    _ensure_schema(conn)
    return conn


def check_db():
    """Try to connect once and return (ok, message). Never raises."""
    try:
        conn = init_db()
        conn.close()
        return True, ("MySQL connection OK." if USE_MYSQL else "Demo database (SQLite) ready.")
    except Exception as err:  # noqa: BLE001 - report, never raise
        return False, str(err)
