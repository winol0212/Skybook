"""Create the database (if missing) and load flightbooking.sql.

Usage:  python setup_db.py
Uses the host/port/user/password from config.py.
"""
import os
import sys
import mysql.connector
from config import DB_CONFIG

SQL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "flightbooking.sql")


def split_statements(sql):
    """Split on ';' while ignoring semicolons inside quotes and -- comments."""
    stmts, buf, quote, i = [], [], None, 0
    while i < len(sql):
        c = sql[i]
        if quote:
            buf.append(c)
            if c == "\\" and i + 1 < len(sql):
                buf.append(sql[i + 1]); i += 1
            elif c == quote:
                quote = None
        elif c in ("'", '"', '`'):
            quote = c; buf.append(c)
        elif c == '-' and sql[i:i + 2] == '--':
            while i < len(sql) and sql[i] != '\n':
                i += 1
            continue
        elif c == ';':
            s = ''.join(buf).strip()
            if s:
                stmts.append(s)
            buf = []
        else:
            buf.append(c)
        i += 1
    s = ''.join(buf).strip()
    if s:
        stmts.append(s)
    return stmts


def main():
    cfg = {k: v for k, v in DB_CONFIG.items() if k != 'database'}
    db = DB_CONFIG['database']
    try:
        conn = mysql.connector.connect(**cfg)
    except mysql.connector.Error as e:
        print(f"Could not connect to MySQL at {cfg['host']}:{cfg['port']}: {e}")
        print("Start the MySQL service first (services.msc -> MySQL80 -> Start, or XAMPP/WAMP).")
        sys.exit(1)

    cur = conn.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{db}`")
    cur.execute(f"USE `{db}`")

    cur.execute("SHOW TABLES")
    if cur.fetchall():
        print(f"Database '{db}' already has tables; skipping schema import.")
        conn.close()
        return

    with open(SQL_FILE, encoding="utf-8") as f:
        stmts = split_statements(f.read())
    for s in stmts:
        cur.execute(s)
    conn.commit()
    conn.close()
    print(f"Done. Created database '{db}' and ran {len(stmts)} statements.")


if __name__ == "__main__":
    main()
