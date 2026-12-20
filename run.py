import sys
from app import app
from config import check_db

if __name__ == "__main__":
    ok, msg = check_db()
    if not ok:
        print("\n[!] Cannot start: database unavailable.\n  " + msg + "\n")
        sys.exit(1)
    print(msg)
    app.run(debug=True)
