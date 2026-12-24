# SkyBook — Flight Booking System

A full-stack flight booking system built with Flask and MySQL by [Winol Fernandes](https://winol0212.github.io/), featuring user and admin modules, flight search and booking, ticket management, and loyalty-points tracking with Bronze-to-Platinum tiers.

[![SkyBook home page](Skybook/docs/screenshot.jpg)](https://skybook-10o5.onrender.com)

**▶ Live demo:** [https://skybook-10o5.onrender.com](https://skybook-10o5.onrender.com) *(free tier — the first load may take ~30–60 seconds to wake up)*

## Table of Contents
- [Project Overview](#project-overview)
- [Features](#features)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation and Setup](#installation-and-setup)
- [Database Configuration](#database-configuration)
- [Running the Application](#running-the-application)
- [API Routes](#api-routes)
- [Database Schema](#database-schema)
- [Features Documentation](#features-documentation)

## Project Overview

This Online Flight Booking Application is a full-featured platform that allows:
- **Users**: Search, book, and manage flight reservations
- **Administrators**: Manage flights, airlines, cities, airports, and staff assignments
- **System**: Handle payments, loyalty programs, tickets, and feedback

The application follows the MVC (Model-View-Controller) architecture using Flask blueprints for modular route management.

## Features

### User Features
- **Flight search** — From/To (with swap), date, passengers and class, with
  result cards showing airline, times, duration, ₹ fare and seats left;
  sort by price/time/duration and filter by airline, non-stop and max price.
  Indian route network across 20 cities/airports (BOM–DEL, BLR–MAA,
  IXE–BLR, DEL–HYD, CJB–MAA, GAU–CCU and more) with realistic ₹ fares.
  The demo is richly seeded (see *Rich demo data* below): 120 flights —
  90 upcoming and 30 past — re-dated relative to today (IST) on each
  boot, so search always has flights and history always has past trips.
- **Seat-map booking** — visual 3–3 cabin grid with occupied seats disabled,
  Business (rows 1–2) and extra-legroom (rows 3–5, +₹499) zone pricing, and
  full server-side validation (no double-booking, capacity, flight status).
- **Payments (demo)** — card number (Luhn), expiry and CVV are validated;
  invalid/expired cards show an error and create **no** ticket. Only the
  card's last 4 digits are stored.
- **Ticket, boarding pass & web check-in** — booking confirmation with PNR,
  a boarding pass with a real QR code (server-side `qrcode` SVG), gate and
  boarding time; check in online (Booked → Checked-in).
- **Cancel & refund** — POST with confirmation, 90% refund shown, loyalty
  points earned are reversed and redeemed points restored.
- **Loyalty programme** — points on every booking; tiers always derived from
  points (Bronze <500, Silver 500+, Gold 1000+, Platinum 1500+); 50 points
  (with 100+) buys 10% off, once per booking, owner only.
- **Accounts** — registration with auto-generated user ID, hashed passwords
  (Werkzeug; seeded demo passwords migrate to hashes on first login), and a
  forgot-password flow that requires a 6-digit reset code with expiry
  (shown on screen in demo mode, clearly labelled — no silent takeover).

### Admin Features
- **Guarded admin area** — every admin page requires sign-in; public admin
  self-registration is disabled (seeded admins only).
- **Flights** — add, edit and delete flights; partial, case-insensitive
  source/destination filtering; assign staff.
- **Analytics** — revenue (₹7.7 lakh+ of active bookings in the seed),
  bookings by route and airline, load factor, flight-status /
  loyalty-tier / class charts (portable SQL, works on both SQLite demo
  and MySQL), plus full bookings (183 tickets) and users (24) tables.
- **CSV export** — download bookings and flights as CSV.
- **Airlines, cities, airports** — add and view reference data.
- **Responsive, dark-mode UI** — works at 390px with scrollable tables,
  styled flash messages on every page, and a hero flight photo.

## Technology Stack

- **Backend Framework**: Flask (Python)
- **Database**: MySQL
- **Frontend**: HTML5, CSS, JavaScript
- **Database Connector**: mysql-connector-python
- **Python Version**: 3.x

## Project Structure

```
flight_booking_system/
├── config.py                    # Database configuration + migrations
├── rich_seed.py                 # Idempotent rich demo data seeding
├── run.py                       # Application entry point
├── flightbooking.sql            # Database schema and sample data
├── requirements.txt            # Python dependencies
├── README.md                   # Original documentation
│
├── app/
│   ├── __init__.py             # Flask app initialization and blueprint registration
│   ├── models.py               # Database models and business logic
│   ├── user_routes.py          # User authentication and booking routes
│   ├── admin_routes.py         # Admin dashboard and management routes
│   ├── adminAuth_Routes.py     # Admin authentication routes
│   │
│   ├── static/                 # Static assets (CSS, JavaScript, images)
│   │
│   └── templates/              # HTML templates
│       ├── landing_page.html   # Homepage
│       ├── index.html          # Main page
│       ├── search.html         # Flight search page
│       ├── search_results.html # Search results display
│       ├── book.html           # Flight booking page
│       │
│       ├── user/               # User templates
│       │   ├── register.html   # User registration
│       │   ├── login.html      # User login
│       │   ├── dashboard.html  # User dashboard
│       │   ├── profile.html    # User profile management
│       │   ├── book_flight.html       # Flight booking interface
│       │   └── change_password.html   # Password change
│       │
│       └── admin/              # Admin templates
│           ├── register.html   # Admin registration
│           ├── login.html      # Admin login
│           ├── dashboard.html  # Admin dashboard
│           ├── add_flight.html # Add flight form
│           ├── add_airline.html       # Add airline form
│           ├── add_airport.html       # Add airport form
│           ├── add_city.html          # Add city form
│           ├── assign_staff.html      # Staff assignment form
│           ├── view_airlines.html     # View all airlines
│           ├── view_airports.html     # View all airports
│           └── view_cities.html       # View all cities
```

## Prerequisites

- Python 3.x installed on your system
- MySQL Server installed and running
- MySQL Workbench (optional, for easier database management)
- VS Code or any Python IDE

## Installation and Setup

### Step 1: Clone the Project
```bash
git clone https://github.com/winol0212/Skybook.git
cd Skybook
```

### Step 2: Install Python Dependencies
```bash
# From the project directory (Skybook/)
# Install required packages
pip install -r requirements.txt

# Or manually install
pip install flask
pip install mysql-connector-python
```

### Step 3: Database Setup
1. Open MySQL Workbench or MySQL Command Line
2. Create the database:
   ```sql
   CREATE DATABASE skybook;
   ```
3. Open the `flightbooking.sql` file and execute all DDL (CREATE TABLE) statements
4. Execute the sample INSERT statements to populate initial data

### Step 4: Configure Database Connection
Set environment variables for your MySQL credentials:
```bash
export DB_HOST=127.0.0.1        # Your MySQL host
export DB_USER=root             # Your MySQL username
export DB_PASSWORD=your-password
export DB_NAME=skybook
```

## Running the Application

### Start the Application
```bash
# From the project directory (Skybook/)
# Run the Flask application
python run.py
```

### Access the Application
1. Open your web browser
2. Go to: `http://127.0.0.1:5000/`
3. You'll see the landing page with options to:
   - Login/Register as a User
   - Login/Register as an Admin

## API Routes

### User Routes (`/user`)
- `GET/POST /user/register` - User registration
- `GET/POST /user/login` - User login
- `GET/POST /user/user_dashboard` - User dashboard
- `GET/POST /user/user_profile` - User profile management
- `GET/POST /user/book_flight` - Book a flight
- `GET /user/my_bookings` - View booked flights
- `GET /user/my_flights` - View flight bookings
- `GET/POST /user/cancel_booking` - Cancel a booking
- `GET /user/change_password` - Change password
- `GET /user/logout` - User logout

### Admin Routes (`/admin`)
- `GET /admin/` - Admin dashboard
- `GET/POST /admin/add_flight` - Add new flight
- `GET /admin/delete_flight/<flight_id>` - Delete flight
- `GET/POST /admin/assign_staff/<flight_id>` - Assign staff to flight
- `GET /admin/view_airlines` - View all airlines
- `GET/POST /admin/add_airline` - Add new airline
- `GET /admin/view_airports` - View all airports
- `GET/POST /admin/add_airport` - Add new airport
- `GET /admin/view_cities` - View all cities
- `GET/POST /admin/add_city` - Add new city

### Admin Auth Routes (`/admin_auth`)
- `GET/POST /admin_auth/login_admin` - Admin login
- `GET/POST /admin/auth/register` - Disabled (seeded admins only)
- `GET /admin_auth/logout_admin` - Admin logout

## Database Schema

### Core Tables

**Users**
- `user_id` (INT, PRIMARY KEY)
- `username` (VARCHAR)
- `email` (VARCHAR)
- `password` (VARCHAR)
- `loyalty_id` (INT, FOREIGN KEY)

**Admin**
- `admin_id` (INT, PRIMARY KEY)
- `admin_name` (VARCHAR)
- `admin_email` (VARCHAR)
- `admin_pwd` (VARCHAR)

**Flight**
- `flight_id` (INT, PRIMARY KEY)
- `arrival` (TIMESTAMP)
- `departure` (TIMESTAMP)
- `source` (VARCHAR)
- `destination` (VARCHAR)
- `airline` (VARCHAR)
- `seats` (INT)
- `duration` (DECIMAL)
- `price` (DECIMAL)
- `status` (VARCHAR)
- `admin_id` (INT, FOREIGN KEY)
- `airline_id` (INT, FOREIGN KEY)

**Ticket**
- `ticket_id` (INT, PRIMARY KEY)
- `passenger_id` (INT, FOREIGN KEY)
- `flight_id` (INT, FOREIGN KEY)
- `user_id` (INT, FOREIGN KEY)
- `seat_no` (VARCHAR)
- `cost` (DECIMAL)
- `class` (VARCHAR - Business, Economy)

**Passenger_Profile**
- `passenger_id` (INT, PRIMARY KEY)
- `user_id` (INT, FOREIGN KEY)
- `f_name` (VARCHAR)
- `m_name` (VARCHAR)
- `l_name` (VARCHAR)
- `dob` (DATE)
- `mobile` (VARCHAR)

**Payment**
- `payment_id` (INT, PRIMARY KEY, AUTO_INCREMENT)
- `card_no` (BIGINT)
- `user_id` (INT, FOREIGN KEY)
- `flight_id` (INT, FOREIGN KEY)
- `expire_date` (DATE)
- `amount` (DECIMAL)

**LoyaltyProgram**
- `loyalty_id` (INT, PRIMARY KEY)
- `user_id` (INT, FOREIGN KEY)
- `points` (INT)
- `tier_level` (VARCHAR)

**Supporting Tables**
- `Airline` - Airline information
- `Airport` - Airport details
- `Cities` - City database
- `Staff` - Staff members
- `Feedback` - User feedback
- `Baggage` - Baggage information
- `Meal` - Meal preferences
- `Staff_Flight` - Staff-Flight assignments
- `Airport_Flight` - Airport-Flight relationships

## Features Documentation

### User Workflow

1. **Registration**
   - User creates account with unique email
   - Password stored in database (consider password hashing for production)

2. **Profile Setup**
   - Complete passenger profile with personal information
   - Required before flight booking

3. **Flight Search and Booking**
   - Search flights by source and destination
   - Select preferred flight and class
   - Choose seats
   - Process payment
   - Generate ticket

4. **Booking Management**
   - View active bookings
   - Cancel bookings if needed
   - Track loyalty points
   - Apply discounts

### Admin Workflow

1. **Authentication**
   - Admin login with credentials
   - Session management

2. **Flight Management**
   - Add new flights with complete details
   - Monitor flight status
   - Delete flights if necessary
   - View all flights with filter options

3. **Resource Management**
   - Add and manage airlines, airports, cities
   - Assign staff to flights
   - Track flight capacity and seat availability

## Security Considerations

- Session-based authentication for both users and admins
- Session timeout set to 3600 seconds (1 hour)
- Set the `SECRET_KEY` environment variable to a long random value in production
- Database credentials should be protected in production environment

## Future Enhancements

- Password hashing and encryption
- Email verification for registration
- Payment gateway integration
- (Implemented) Seat-map selection, QR boarding pass, web check-in
- Email notifications for bookings
- Mobile application
- Flight rating and review system
- Advanced analytics and reporting

## Troubleshooting

### Common Issues

**"Connection refused" error**
- Ensure MySQL server is running
- Check database credentials in `config.py`
- Verify database name is correct

**"Module not found" error**
- Ensure all packages in `requirements.txt` are installed
- Use: `pip install -r requirements.txt`

**Port 5000 already in use**
- Change port in `run.py`: `app.run(debug=True, port=5001)`
- Or kill the process using port 5000

**Database tables not created**
- Execute all DDL statements from `flightbooking.sql`
- Verify database was created successfully

## Support and Documentation

For issues or questions, refer to:
- Flask Documentation: https://flask.palletsprojects.com/
- MySQL Documentation: https://dev.mysql.com/doc/
- Python Documentation: https://docs.python.org/3/

---

## Author

**Winol Fernandes** — [Portfolio](https://winol0212.github.io/) · [GitHub](https://github.com/winol0212) · [LinkedIn](https://www.linkedin.com/in/winol-fernandes-803591349)

## Live demo mode

With no database settings, SkyBook runs in demo mode on an embedded SQLite
database seeded from `flightbooking.sql` — no MySQL server needed:

```bash
pip install -r requirements.txt
gunicorn wsgi:app
```

Demo logins: user `alice@example.com` / `pass123`,
admin `alice@example.com` / `password123`.
Both login pages have a one-tap demo autofill button.
Try booking with the demo card `4111 1111 1111 1111`, any future expiry
(MM/YY) and any 3-digit CVV. The demo database is reseeded/refreshed
automatically (Indian routes, near-future dates) and schema migrations are
idempotent, so redeploys are safe.

### Rich demo data

On first boot (SQLite demo and MySQL alike) `rich_seed.py` idempotently
fills the demo — matched by `seed_key`/email, inserting only what is
missing, so redeploys and Neon restores never duplicate records and a
booking you cancel/check in, your loyalty points and your password are
never reset. Managed flight dates are re-based relative to today in
Asia/Kolkata (IST) on each boot. Seeded totals:

- **24 users** with passenger profiles and varied loyalty points/tiers
  (7 Bronze, 7 Silver, 6 Gold, 4 Platinum).
- **120 flights**: 90 upcoming + 30 past (28 Completed), 70 routes over
  20 Indian cities/airports and 5 airlines (IndiGo, Air India, Air India
  Express, Akasa Air, SpiceJet), ₹2,499–₹6,899 base fares, varied seat
  occupancy/load factor per flight.
- **183 tickets / 129 PNRs** with a payment per PNR: 79 Booked
  (confirmed), 69 Checked-in, 20 Cancelled and 15 Refunded (90% refund
  amounts), 150 Economy + 33 Business, seats, gates, loyalty
  points earned/redeemed and some 10% loyalty discounts. Plus staff and
  airport assignments, baggage/meals for checked-in passengers and
  feedback rows, so admin analytics, bookings/users tables and both CSV
  exports are full.
- **Alice** (`alice@example.com` / `pass123`, 500 points, Silver) has
  23 bookings — 13 upcoming and 10 past, including checked-in,
  cancelled and refunded trips — so My Bookings, ticket/QR boarding
  pass, check-in, cancel/refund and discount flows can all be tried
  immediately.

All seeded demo accounts (passwords migrate to hashes on first login):

| Email | Password | Tier |
|---|---|---|
| alice@example.com | pass123 | Silver (500 pts) |
| bob@example.com | pass456 | Gold |
| charlie@example.com | mypwd123 | Bronze |
| david@example.com | pwd12345 | Silver |
| eve@example.com | adminpass | Platinum |
| frank@example.com | userpass1 | Bronze |
| priya@example.com | priya123 | Platinum |
| rohan@example.com | rohan123 | Gold |
| sneha@example.com | sneha123 | Silver |
| arjun@example.com | arjun123 | Bronze |
| kavya@example.com | kavya123 | Platinum |
| vikram@example.com | vikram123 | Silver |
| ananya@example.com | ananya123 | Gold |
| rahul@example.com | rahul123 | Bronze |
| meera@example.com | meera123 | Silver |
| aditya@example.com | aditya123 | Gold |
| isha@example.com | isha123 | Bronze |
| karan@example.com | karan123 | Platinum |
| divya@example.com | divya123 | Silver |
| nikhil@example.com | nikhil123 | Bronze |
| pooja@example.com | pooja123 | Gold |
| sanjay@example.com | sanjay123 | Silver |
| rhea@example.com | rhea123 | Bronze |
| manoj@example.com | manoj123 | Gold |

Admin: `alice@example.com` / `password123` (also bob@example.com /
adminpass1 and carol@example.com / securepwd2).

To use MySQL instead, set `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`
and `DB_NAME` environment variables.

## SQLite primary + Neon backup

In demo/default mode **SQLite is the primary database**: all reads and
writes go to the local SQLite file (`skybook_demo.db`, or `SQLITE_PATH`),
seeded from `flightbooking.sql` exactly as before. Optionally, a snapshot
of that file can be backed up to [Neon](https://neon.tech/) (Postgres) so
demo data — bookings, registered users, admin edits — survives a restart
or redeploy on hosts with an ephemeral disk (such as Render's free tier).
Neon is **backup only**; the app never reads live data from it.

### Enable it (Render)

1. Create a free Neon project/database and copy its connection string
   (it looks like `postgresql://user:password@host/dbname?sslmode=require`).
2. On Render: open the SkyBook service → **Environment** → **Add
   Environment Variable** → key `NEON_DATABASE_URL`, value = the Neon
   connection string → **Save Changes** (Render redeploys automatically).
   `BACKUP_DATABASE_URL` is accepted as an alias.
3. After the redeploy, sign in as admin and open `/admin/backup/status`
   to confirm, or trigger a snapshot immediately with
   `POST /admin/backup/neon` (admin login required). Locally:
   `python -m backup status` / `python -m backup backup`.

No credentials are stored in the code; the connection string is read only
from the environment. Until `NEON_DATABASE_URL` is set, nothing changes:
the app runs on SQLite alone, exactly as before.

### How it works

- **Restore on boot:** if the local SQLite file is missing or empty and a
  Neon snapshot exists, it is restored *before* seeding, so the demo seed
  never overwrites restored data. A local database that already has data
  is never overwritten.
- **Backup after writes:** each commit schedules a debounced background
  snapshot (default 5 s, `BACKUP_DEBOUNCE_SECONDS` to change). It runs in
  a daemon thread, is coalesced across bursts of writes, skips unchanged
  snapshots, keeps the last 5, and never blocks or fails a request — a
  Neon/network error is only logged.
- Snapshots are a consistent copy of the SQLite file (SQLite online
  backup API) stored as one `BYTEA` blob in the `skybook_sqlite_backup`
  table with timestamp, SHA-256 checksum and size; the checksum and
  SQLite integrity are verified before any restore.
- **MySQL mode:** if `DB_HOST` is set, the Neon backup is skipped —
  MySQL is already an external, persistent database and there is no local
  SQLite file to snapshot.

### Limitations

- This is a periodic snapshot, not real-time replication: writes made in
  the last few seconds before a crash/restart (inside the debounce
  window) may not be in the latest snapshot.
- One app instance is assumed. Running multiple instances against the
  same Neon backup table could overwrite each other's snapshots.
- The whole database file is uploaded per snapshot, so it suits a small
  demo database, not a large production one. For production scale, use
  MySQL/Postgres as the primary database instead.
- Restoring only happens into a missing/empty local database; to force a
  restore locally use `python -m backup restore --force` (this overwrites
  the local file, so use it deliberately).
