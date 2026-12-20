import sys
from app import app
from flask import render_template
from config import check_db

@app.route('/')
def landing_page():
    return render_template('landing_page.html')

if __name__ == "__main__":
    ok, msg = check_db()
    if not ok:
        print("\n[!] Cannot start: could not connect to MySQL.\n  " + msg + "\n")
        sys.exit(1)
    print(msg)
    app.run(debug=True)
