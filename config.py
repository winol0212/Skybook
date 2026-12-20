import os
import mysql.connector

# Edit these values, or set environment variables (DB_HOST, DB_PORT, DB_USER,
# DB_PASSWORD, DB_NAME) to override them without touching the code.
DB_CONFIG = {
    'host': os.environ.get('DB_HOST', '127.0.0.1'),
    'port': int(os.environ.get('DB_PORT', 3306)),   # XAMPP/MariaDB sometimes uses a different port
    'user': os.environ.get('DB_USER', 'root'),
    'password': os.environ.get('DB_PASSWORD', ''),
    'database': os.environ.get('DB_NAME', 'csce5350_grp5_flightbooking'),
    'connection_timeout': 5,
}


def init_db():
    """Open and return a new MySQL connection (callers close it)."""
    return mysql.connector.connect(**DB_CONFIG)


def check_db():
    """Try to connect once and return (ok, message). Never raises."""
    try:
        conn = init_db()
        conn.close()
        return True, "Database connection OK."
    except mysql.connector.Error as err:
        host, port = DB_CONFIG['host'], DB_CONFIG['port']
        if err.errno == 2003:
            hint = (f"MySQL is not running on {host}:{port}. Start the MySQL service "
                    "(services.msc -> MySQL80 -> Start, or start MySQL in XAMPP/WAMP), "
                    "or fix 'port' in config.py.")
        elif err.errno == 1045:
            hint = "Wrong MySQL user/password. Update 'user'/'password' in config.py."
        elif err.errno == 1049:
            hint = ("Database '%s' does not exist. Run:  python setup_db.py"
                    % DB_CONFIG['database'])
        else:
            hint = "See the error above."
        return False, f"{err}\n  -> {hint}"
