"""SkyBook data layer. All SQL is portable between MySQL and the SQLite
demo (no CONCAT/DATE_FORMAT/etc.); route labels are built in Python."""
import hashlib
import re
import secrets
import string
from datetime import datetime, timedelta

from werkzeug.security import check_password_hash, generate_password_hash

from config import CITY_CODES, init_db, tier_for_points

ACTIVE_TICKET_STATUSES = ('Booked', 'Checked-in')
BUSINESS_ROWS = 2
EXTRA_LEGROOM_ROWS = (3, 4, 5)
EXTRA_LEGROOM_FEE = 499
BUSINESS_MULTIPLIER = 2.2
DISCOUNT_POINTS_COST = 50
DISCOUNT_MIN_POINTS = 100
CANCELLATION_REFUND_RATE = 0.9


def parse_dt(value):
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


def _rows(query, params=()):
    conn = init_db()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(query, params)
        return cur.fetchall()
    finally:
        conn.close()


def _row(query, params=()):
    rows = _rows(query, params)
    return rows[0] if rows else None


def _next_id(cur, table, column):
    cur.execute(f"SELECT MAX({column}) FROM {table}")
    result = cur.fetchone()
    value = result[0] if result else None
    return int(value) + 1 if value else 1


# ---------------------------------------------------------------- passwords
def is_hashed(stored):
    return bool(stored) and (str(stored).startswith(('scrypt:', 'pbkdf2:')))


def verify_and_migrate(table, id_column, row_id, password_column, stored, supplied):
    """Check a password; transparently hash legacy plaintext on success."""
    if stored is None or supplied is None:
        return False
    if is_hashed(stored):
        return check_password_hash(stored, supplied)
    if str(stored) != str(supplied):
        return False
    conn = init_db()
    try:
        cur = conn.cursor()
        cur.execute(f"UPDATE {table} SET {password_column} = %s WHERE {id_column} = %s",
                    (generate_password_hash(supplied), row_id))
        conn.commit()
    finally:
        conn.close()
    return True


# --------------------------------------------------------------------- users
def get_user_by_email(email):
    return _row("SELECT * FROM Users WHERE LOWER(email) = LOWER(%s) "
                "ORDER BY user_id LIMIT 1", ((email or '').strip(),))


def get_user_by_id(user_id):
    return _row("SELECT * FROM Users WHERE user_id = %s", (user_id,))


def get_admin_by_email(email):
    return _row("SELECT * FROM Admin WHERE LOWER(admin_email) = LOWER(%s) "
                "ORDER BY admin_id LIMIT 1", ((email or '').strip(),))


def register_user(username, email, password):
    """Auto-generated id + loyalty row + passenger profile. Returns user_id.
    Raises ValueError on duplicate email."""
    conn = init_db()
    try:
        cur = conn.cursor()
        cur.execute("SELECT user_id FROM Users WHERE LOWER(email) = LOWER(%s)", (email,))
        if cur.fetchone():
            raise ValueError('Email is already registered!')
        user_id = _next_id(cur, 'Users', 'user_id')
        loyalty_id = _next_id(cur, 'LoyaltyProgram', 'loyalty_id')
        cur.execute("INSERT INTO Users (user_id, username, email, password, loyalty_id) "
                    "VALUES (%s,%s,%s,%s,%s)",
                    (user_id, username, email, generate_password_hash(password), loyalty_id))
        cur.execute("INSERT INTO LoyaltyProgram (loyalty_id, user_id, points, tier_level) "
                    "VALUES (%s,%s,0,'Bronze')", (loyalty_id, user_id))
        passenger_id = _next_id(cur, 'Passenger_Profile', 'passenger_id')
        first = username.split()[0] if username.split() else username
        cur.execute("INSERT INTO Passenger_Profile (passenger_id, user_id, f_name) "
                    "VALUES (%s,%s,%s)", (passenger_id, user_id, first))
        conn.commit()
        return user_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_user_password(user_id, new_password):
    conn = init_db()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE Users SET password = %s WHERE user_id = %s",
                    (generate_password_hash(new_password), user_id))
        conn.commit()
    finally:
        conn.close()


def create_reset_code(email):
    """Store a hashed 6-digit reset code (15 min expiry); return the code.
    Demo mode shows the code on screen (no mail server); it is still
    required to reset, so knowing an email alone cannot take over."""
    user = get_user_by_email(email)
    if not user:
        return None
    code = ''.join(secrets.choice(string.digits) for _ in range(6))
    expires = (datetime.now() + timedelta(minutes=15)).strftime('%Y-%m-%d %H:%M:%S')
    conn = init_db()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM PwdReset WHERE LOWER(pwd_reset_email) = LOWER(%s)", (email,))
        reset_id = _next_id(cur, 'PwdReset', 'pwd_reset_id')
        cur.execute("INSERT INTO PwdReset (pwd_reset_id, pwd_reset_email, "
                    "pwd_reset_selector, pwd_reset_token, pwd_reset_expires, user_id) "
                    "VALUES (%s,%s,%s,%s,%s,%s)",
                    (reset_id, email, 'demo-code', generate_password_hash(code),
                     expires, user['user_id']))
        conn.commit()
        return code
    finally:
        conn.close()


def reset_password_with_code(email, code, new_password):
    row = _row("SELECT * FROM PwdReset WHERE LOWER(pwd_reset_email) = LOWER(%s) "
               "ORDER BY pwd_reset_id DESC LIMIT 1", ((email or '').strip(),))
    if not row or not is_hashed(row['pwd_reset_token']):
        return False, 'No reset code found. Please request a new code.'
    expires = parse_dt(row['pwd_reset_expires'])
    if expires and expires < datetime.now():
        return False, 'Reset code has expired. Please request a new code.'
    if not check_password_hash(row['pwd_reset_token'], (code or '').strip()):
        return False, 'Incorrect reset code. Please check and try again.'
    update_user_password(row['user_id'], new_password)
    conn = init_db()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM PwdReset WHERE pwd_reset_id = %s", (row['pwd_reset_id'],))
        conn.commit()
    finally:
        conn.close()
    return True, 'Password reset successful. Please log in.'


def get_user_profile(user_id):
    return _row("SELECT * FROM Passenger_Profile WHERE user_id = %s "
                "ORDER BY passenger_id LIMIT 1", (user_id,))


def check_if_user_has_passenger_profile(user_id):
    return get_user_profile(user_id) is not None


def update_user_profile(user_id, f_name, m_name, l_name, dob):
    conn = init_db()
    try:
        cur = conn.cursor()
        cur.execute("SELECT passenger_id FROM Passenger_Profile WHERE user_id = %s", (user_id,))
        existing = cur.fetchone()
        if existing:
            cur.execute("UPDATE Passenger_Profile SET f_name=%s, m_name=%s, l_name=%s, "
                        "dob=%s WHERE user_id=%s",
                        (f_name, m_name, l_name, dob or None, user_id))
        else:
            passenger_id = _next_id(cur, 'Passenger_Profile', 'passenger_id')
            cur.execute("INSERT INTO Passenger_Profile (passenger_id, user_id, dob, "
                        "f_name, m_name, l_name) VALUES (%s,%s,%s,%s,%s,%s)",
                        (passenger_id, user_id, dob or None, f_name, m_name, l_name))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_loyalty_points(user_id):
    loyalty = _row("SELECT points, tier_level FROM LoyaltyProgram WHERE user_id = %s",
                   (user_id,))
    if not loyalty:
        return {'points': 0, 'tier_level': 'Bronze'}
    loyalty['points'] = int(loyalty['points'] or 0)
    loyalty['tier_level'] = tier_for_points(loyalty['points'])
    return loyalty


def _adjust_points(cur, user_id, delta):
    cur.execute("SELECT loyalty_id, points FROM LoyaltyProgram WHERE user_id = %s", (user_id,))
    row = cur.fetchone()
    if not row:
        loyalty_id = _next_id(cur, 'LoyaltyProgram', 'loyalty_id')
        points = max(0, delta)
        cur.execute("INSERT INTO LoyaltyProgram (loyalty_id, user_id, points, tier_level) "
                    "VALUES (%s,%s,%s,%s)", (loyalty_id, user_id, points, tier_for_points(points)))
        return points
    points = max(0, int(row[1] or 0) + delta)
    cur.execute("UPDATE LoyaltyProgram SET points=%s, tier_level=%s WHERE loyalty_id=%s",
                (points, tier_for_points(points), row[0]))
    return points


# ------------------------------------------------------------------- flights
def enrich_flight(flight, booked_seats=None):
    flight = dict(flight)
    flight['departure_dt'] = parse_dt(flight.get('departure'))
    flight['arrival_dt'] = parse_dt(flight.get('arrival'))
    flight['source_code'] = flight.get('source_code') or CITY_CODES.get(
        flight.get('source'), (flight.get('source') or '')[:3].upper())
    flight['dest_code'] = flight.get('dest_code') or CITY_CODES.get(
        flight.get('destination'), (flight.get('destination') or '')[:3].upper())
    flight['flight_no'] = flight.get('flight_no') or f"SB-{100 + int(flight['flight_id'])}"
    flight['stops'] = int(flight.get('stops') or 0)
    flight['price'] = float(flight.get('price') or 0)
    flight['rows'] = max(1, int(flight.get('seats') or 180) // 6)
    flight['capacity'] = flight['rows'] * 6
    if booked_seats is None:
        booked_seats = active_booked_seats(flight['flight_id'])
    occupied = occupied_seats(flight, booked_seats)
    flight['occupied_count'] = len(occupied)
    flight['seats_left'] = max(0, flight['capacity'] - len(occupied))
    flight['bookable'] = (flight.get('status') == 'Scheduled'
                          and flight['seats_left'] > 0)
    initials = ''.join(w[0] for w in str(flight.get('airline') or 'SB').split()[:2]).upper()
    flight['airline_initials'] = initials or 'SB'
    return flight


def get_flight_by_id(flight_id):
    flight = _row("SELECT * FROM Flight WHERE flight_id = %s", (flight_id,))
    return enrich_flight(flight) if flight else None


def get_all_flights(source=None, destination=None):
    """Admin list; partial, case-insensitive source/destination filter."""
    query = "SELECT * FROM Flight WHERE 1=1"
    params = []
    if source:
        query += " AND LOWER(source) LIKE LOWER(%s)"
        params.append(f"%{source.strip()}%")
    if destination:
        query += " AND LOWER(destination) LIKE LOWER(%s)"
        params.append(f"%{destination.strip()}%")
    query += " ORDER BY departure, flight_id"
    return [enrich_flight(f) for f in _rows(query, params)]


def search_flights(source='', destination='', travel_date='', passengers=1,
                   travel_class='Economy', sort='price', airline='',
                   non_stop=False, max_price=None):
    flights = [enrich_flight(f) for f in
               _rows("SELECT * FROM Flight ORDER BY departure, flight_id")]
    now = datetime.now()
    results = []
    for f in flights:
        if f['departure_dt'] and f['departure_dt'] < now - timedelta(hours=1):
            continue
        if source and source.strip().lower() not in (
                f['source'].lower(), f['source_code'].lower()):
            if source.strip().lower() not in f['source'].lower():
                continue
        if destination and destination.strip().lower() not in (
                f['destination'].lower(), f['dest_code'].lower()):
            if destination.strip().lower() not in f['destination'].lower():
                continue
        if travel_date and f['departure_dt'] and \
                f['departure_dt'].strftime('%Y-%m-%d') != travel_date:
            continue
        if airline and f['airline'].lower() != airline.strip().lower():
            continue
        if non_stop and f['stops'] > 0:
            continue
        fare = seat_price(f, BUSINESS_ROWS if travel_class == 'Business' else 10)
        f['display_price'] = fare
        if max_price and fare > float(max_price):
            continue
        if f['status'] == 'Scheduled' and f['seats_left'] < passengers:
            continue
        results.append(f)
    if sort == 'time':
        results.sort(key=lambda f: f['departure_dt'] or datetime.max)
    elif sort == 'duration':
        results.sort(key=lambda f: float(f.get('duration') or 99))
    else:
        results.sort(key=lambda f: f['display_price'])
    return results


def get_cities():
    rows = _rows("SELECT city FROM Cities ORDER BY city")
    cities = [r['city'] for r in rows]
    for city in CITY_CODES:
        if city not in cities:
            cities.append(city)
    return [{'city': c, 'code': CITY_CODES.get(c, c[:3].upper())}
            for c in sorted(set(cities))]


def get_airline_names():
    return [r['name'] for r in _rows("SELECT DISTINCT name FROM Airline ORDER BY name")]


# --------------------------------------------------------------------- seats
def seat_label(row, letter):
    return f"{row}{letter}"


def parse_seat(label):
    match = re.fullmatch(r'(\d{1,2})([A-F])', str(label or '').strip().upper())
    if not match:
        return None
    return int(match.group(1)), match.group(2)


def pseudo_occupied(flight_id, label):
    """Deterministic seeded occupancy so the demo cabin looks lived-in and
    seats_left is stable between page loads."""
    digest = hashlib.md5(f"skybook-{flight_id}-{label}".encode()).hexdigest()
    return int(digest[:6], 16) % 100 < 32


def active_booked_seats(flight_id):
    rows = _rows("SELECT seat_no FROM Ticket WHERE flight_id = %s "
                 "AND COALESCE(status,'Booked') IN ('Booked','Checked-in')", (flight_id,))
    return {str(r['seat_no']).upper() for r in rows if parse_seat(r['seat_no'])}


def occupied_seats(flight, booked=None):
    if booked is None:
        booked = active_booked_seats(flight['flight_id'])
    occupied = set(booked)
    for row in range(1, flight['rows'] + 1):
        for letter in 'ABCDEF':
            label = seat_label(row, letter)
            if pseudo_occupied(flight['flight_id'], label):
                occupied.add(label)
    return occupied


def seat_price(flight, row):
    base = float(flight['price'])
    if row <= BUSINESS_ROWS:
        return round(base * BUSINESS_MULTIPLIER, 2)
    if row in EXTRA_LEGROOM_ROWS:
        return round(base + EXTRA_LEGROOM_FEE, 2)
    return round(base, 2)


def seat_zone(row):
    if row <= BUSINESS_ROWS:
        return 'Business'
    if row in EXTRA_LEGROOM_ROWS:
        return 'Extra legroom'
    return 'Economy'


def build_seat_map(flight, travel_class):
    occupied = occupied_seats(flight)
    rows = []
    for row in range(1, flight['rows'] + 1):
        zone = seat_zone(row)
        allowed = (zone == 'Business') if travel_class == 'Business' else (zone != 'Business')
        seats = []
        for letter in 'ABCDEF':
            label = seat_label(row, letter)
            seats.append({'label': label, 'row': row, 'letter': letter,
                          'occupied': label in occupied, 'allowed': allowed,
                          'zone': zone, 'price': seat_price(flight, row)})
        rows.append({'row': row, 'zone': zone, 'seats': seats})
    return rows


# ------------------------------------------------------------------- payment
def validate_payment_details(card_no, expire_date, cvv=None):
    """Raises ValueError with a user-facing message. Accepts MM/YY or
    YYYY-MM-DD expiry. Returns (digits, expiry_date_str)."""
    digits = re.sub(r'[\s-]', '', str(card_no or ''))
    if not digits.isdigit() or len(digits) != 16:
        raise ValueError('Invalid card number. It must be 16 digits.')
    total, alternate = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alternate:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
        alternate = not alternate
    if total % 10 != 0:
        raise ValueError('Invalid card number. Please check and try again.')
    expiry = str(expire_date or '').strip()
    match = re.fullmatch(r'(\d{2})/(\d{2})', expiry)
    if match:
        month, year = int(match.group(1)), 2000 + int(match.group(2))
        if not 1 <= month <= 12:
            raise ValueError('Invalid expiry date. Use MM/YY.')
        expiry_dt = datetime(year, month, 1) + timedelta(days=32)
        expiry_dt = expiry_dt.replace(day=1) - timedelta(days=1)
        expiry_str = expiry_dt.strftime('%Y-%m-%d')
    else:
        expiry_dt = parse_dt(expiry)
        if expiry_dt is None:
            raise ValueError('Invalid expiry date. Use MM/YY.')
        expiry_str = expiry_dt.strftime('%Y-%m-%d')
    if expiry_dt.date() < datetime.now().date():
        raise ValueError('Card has expired. Please use a different card.')
    if cvv is not None and not re.fullmatch(r'\d{3}', str(cvv).strip()):
        raise ValueError('Invalid CVV. It must be 3 digits.')
    return digits, expiry_str


# ------------------------------------------------------------------- booking
def book_flight(user_id, flight_id, seats, card_no, expire_date, cvv=None,
                passenger_name='', travel_class='Economy', apply_discount=False):
    """Validate everything server-side, then book atomically.
    Raises ValueError (nothing is written) on any problem."""
    seats = [str(s).strip().upper() for s in seats if str(s).strip()]
    if not seats:
        raise ValueError('Please select at least one seat.')
    if len(seats) != len(set(seats)):
        raise ValueError('The same seat was selected more than once.')
    if len(seats) > 9:
        raise ValueError('You can book at most 9 seats at a time.')
    digits, expiry_str = validate_payment_details(card_no, expire_date, cvv)

    conn = init_db()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM Flight WHERE flight_id = %s", (flight_id,))
        flight_row = cur.fetchone()
        if not flight_row:
            raise ValueError('Flight not found.')
        flight = enrich_flight(flight_row)
        if flight['status'] != 'Scheduled':
            raise ValueError(f"This flight is {flight['status']} and cannot be booked.")
        if flight['departure_dt'] and flight['departure_dt'] < datetime.now():
            raise ValueError('This flight has already departed.')
        cur.execute("SELECT passenger_id, f_name, l_name FROM Passenger_Profile "
                    "WHERE user_id = %s ORDER BY passenger_id LIMIT 1", (user_id,))
        profile = cur.fetchone()
        if not profile:
            raise ValueError('Please update your profile before booking a flight.')
        occupied = occupied_seats(flight)
        total = 0.0
        for label in seats:
            parsed = parse_seat(label)
            if not parsed or not 1 <= parsed[0] <= flight['rows']:
                raise ValueError(f'Seat {label} does not exist on this flight.')
            row = parsed[0]
            if travel_class == 'Business' and row > BUSINESS_ROWS:
                raise ValueError(f'Seat {label} is not a Business seat.')
            if travel_class != 'Business' and row <= BUSINESS_ROWS:
                raise ValueError(f'Seat {label} is a Business seat. '
                                 'Choose Economy seats or switch class.')
            if label in occupied:
                raise ValueError(f'Seat {label} is already booked. '
                                 'Please choose another seat.')
            total += seat_price(flight, row)
        if len(seats) > flight['seats_left']:
            raise ValueError('Not enough seats left on this flight.')

        points_redeemed = 0
        discount = 0.0
        if apply_discount:
            loyalty = get_loyalty_points(user_id)
            if loyalty['points'] < DISCOUNT_MIN_POINTS:
                raise ValueError(f"You need at least {DISCOUNT_MIN_POINTS} loyalty "
                                 'points to use the 10% discount.')
            discount = round(total * 0.10, 2)
            points_redeemed = DISCOUNT_POINTS_COST
        payable = round(total - discount, 2)

        name = (passenger_name or '').strip() or ' '.join(
            p for p in [profile.get('f_name'), profile.get('l_name')] if p).strip()
        pnr = ''.join(secrets.choice(string.ascii_uppercase + string.digits)
                      for _ in range(6))
        plain = conn.cursor()
        # Store only the card's last 4 digits, never the full number.
        plain.execute("INSERT INTO Payment (card_no, user_id, flight_id, expire_date, amount) "
                      "VALUES (%s,%s,%s,%s,%s)",
                      (int(digits[-4:]), user_id, flight_id, expiry_str, payable))
        ticket_ids = []
        for i, label in enumerate(seats):
            row = parse_seat(label)[0]
            cost = seat_price(flight, row)
            if discount:
                cost = round(cost * 0.9, 2)
            points_earned = max(10, int(cost // 100))
            ticket_id = _next_id(plain, 'Ticket', 'ticket_id')
            plain.execute(
                "INSERT INTO Ticket (ticket_id, passenger_id, flight_id, user_id, seat_no, "
                "cost, class, pnr, status, discount_applied, points_earned, "
                "points_redeemed, passenger_name) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,"
                "'Booked',%s,%s,%s,%s)",
                (ticket_id, profile['passenger_id'], flight_id, user_id, label, cost,
                 'Business' if row <= BUSINESS_ROWS else 'Economy', pnr,
                 1 if discount else 0, points_earned,
                 points_redeemed if i == 0 else 0, name))
            ticket_ids.append((ticket_id, points_earned))
        plain.execute("UPDATE Passenger_Profile SET flight_id = %s WHERE user_id = %s",
                      (flight_id, user_id))
        earned_total = sum(p for _, p in ticket_ids)
        _adjust_points(plain, user_id, earned_total - points_redeemed)
        conn.commit()
        return {'pnr': pnr, 'ticket_ids': [t for t, _ in ticket_ids],
                'total': payable, 'discount': discount,
                'points_earned': earned_total, 'points_redeemed': points_redeemed,
                'seats': seats}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_booked_flights(user_id):
    rows = _rows(
        "SELECT t.ticket_id, t.seat_no, t.cost, t.class, t.pnr, "
        "COALESCE(t.status,'Booked') AS ticket_status, t.discount_applied, "
        "t.points_earned, t.points_redeemed, t.gate, t.refund_amount, "
        "t.passenger_name, f.* FROM Ticket t JOIN Flight f "
        "ON f.flight_id = t.flight_id WHERE t.user_id = %s "
        "ORDER BY f.departure DESC, t.ticket_id DESC", (user_id,))
    bookings = []
    for r in rows:
        flight = enrich_flight(r)
        flight.update({k: r[k] for k in
                       ('ticket_id', 'seat_no', 'cost', 'class', 'pnr',
                        'ticket_status', 'discount_applied', 'points_earned',
                        'points_redeemed', 'gate', 'refund_amount', 'passenger_name')})
        flight['cost'] = float(r['cost'] or 0)
        bookings.append(flight)
    return bookings


def get_ticket_detail(ticket_id, user_id=None):
    query = ("SELECT t.ticket_id, t.seat_no, t.cost, t.class, t.pnr, "
             "COALESCE(t.status,'Booked') AS ticket_status, t.discount_applied, "
             "t.points_earned, t.points_redeemed, t.gate, t.refund_amount, "
             "t.passenger_name, t.user_id AS owner_id, u.username, u.email, f.* "
             "FROM Ticket t JOIN Flight f ON f.flight_id = t.flight_id "
             "JOIN Users u ON u.user_id = t.user_id WHERE t.ticket_id = %s")
    params = [ticket_id]
    if user_id is not None:
        query += " AND t.user_id = %s"
        params.append(user_id)
    row = _row(query, params)
    if not row:
        return None
    flight = enrich_flight(row)
    flight.update({k: row[k] for k in row if k not in flight or k in
                   ('ticket_id', 'seat_no', 'cost', 'class', 'pnr', 'ticket_status',
                    'discount_applied', 'points_earned', 'points_redeemed', 'gate',
                    'refund_amount', 'passenger_name', 'owner_id', 'username', 'email')})
    flight['cost'] = float(row['cost'] or 0)
    if not flight.get('gate'):
        flight['gate'] = gate_for_flight(flight['flight_id'])
    if flight['departure_dt']:
        flight['boarding_dt'] = flight['departure_dt'] - timedelta(minutes=45)
    return flight


def gate_for_flight(flight_id):
    return f"{chr(65 + (int(flight_id) % 4))}{1 + (int(flight_id) * 7) % 24}"


def check_in(user_id, ticket_id):
    ticket = get_ticket_detail(ticket_id, user_id)
    if not ticket:
        raise ValueError('Booking not found.')
    if ticket['ticket_status'] == 'Checked-in':
        raise ValueError('You are already checked in for this flight.')
    if ticket['ticket_status'] != 'Booked':
        raise ValueError(f"Cannot check in: booking is {ticket['ticket_status']}.")
    if ticket['status'] != 'Scheduled':
        raise ValueError(f"Cannot check in: flight is {ticket['status']}.")
    gate = gate_for_flight(ticket['flight_id'])
    conn = init_db()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE Ticket SET status='Checked-in', gate=%s "
                    "WHERE ticket_id=%s AND user_id=%s", (gate, ticket_id, user_id))
        conn.commit()
    finally:
        conn.close()
    return gate


def cancel_booked_flight(ticket_id, user_id):
    """Cancel with refund + loyalty reversal. Returns result dict."""
    ticket = get_ticket_detail(ticket_id, user_id)
    if not ticket:
        raise ValueError('Booking not found.')
    if ticket['ticket_status'] == 'Cancelled':
        raise ValueError('This booking is already cancelled.')
    if ticket['ticket_status'] == 'Checked-in':
        raise ValueError('Checked-in bookings cannot be cancelled online.')
    refund = round(float(ticket['cost']) * CANCELLATION_REFUND_RATE, 2)
    conn = init_db()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE Ticket SET status='Cancelled', refund_amount=%s "
                    "WHERE ticket_id=%s AND user_id=%s", (refund, ticket_id, user_id))
        if cur.rowcount == 0:
            raise ValueError('Booking could not be cancelled.')
        _adjust_points(cur, user_id,
                       int(ticket.get('points_redeemed') or 0)
                       - int(ticket.get('points_earned') or 0))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return {'refund': refund, 'pnr': ticket.get('pnr'),
            'points_restored': int(ticket.get('points_redeemed') or 0),
            'points_reversed': int(ticket.get('points_earned') or 0)}


def apply_discount(user_id, booking_id):
    """10% off once per booking, owner only, 50 points (needs 100+)."""
    ticket = get_ticket_detail(booking_id, user_id)
    if not ticket:
        return False, 'Booking not found.'
    if ticket['ticket_status'] != 'Booked':
        return False, f"Discount cannot be applied to a {ticket['ticket_status']} booking."
    if int(ticket.get('discount_applied') or 0):
        return False, 'Discount has already been applied to this booking.'
    loyalty = get_loyalty_points(user_id)
    if loyalty['points'] < DISCOUNT_MIN_POINTS:
        return False, (f"You need at least {DISCOUNT_MIN_POINTS} points "
                       f"(you have {loyalty['points']}).")
    new_cost = round(float(ticket['cost']) * 0.9, 2)
    conn = init_db()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE Ticket SET cost=%s, discount_applied=1, "
                    "points_redeemed=COALESCE(points_redeemed,0)+%s "
                    "WHERE ticket_id=%s AND user_id=%s AND COALESCE(discount_applied,0)=0",
                    (new_cost, DISCOUNT_POINTS_COST, booking_id, user_id))
        if cur.rowcount == 0:
            conn.rollback()
            return False, 'Discount has already been applied to this booking.'
        _adjust_points(cur, user_id, -DISCOUNT_POINTS_COST)
        conn.commit()
    finally:
        conn.close()
    return True, f"10% discount applied. New fare ₹{new_cost:,.0f} ({DISCOUNT_POINTS_COST} points used)."


# --------------------------------------------------------------------- admin
def add_flight(data):
    conn = init_db()
    try:
        cur = conn.cursor()
        flight_id = data.get('flight_id') or _next_id(cur, 'Flight', 'flight_id')
        cur.execute(
            "INSERT INTO Flight (flight_id, arrival, departure, destination, source, "
            "airline, seats, duration, price, status, issue, last_seat, bus_seats, "
            "last_bus_seat, admin_id, airline_id, city, source_code, dest_code, "
            "flight_no, stops) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,"
            "%s,%s,%s,%s,%s,%s)",
            (flight_id, data['arrival'], data['departure'], data['destination'],
             data['source'], data['airline'], data['seats'], data['duration'],
             data['price'], data['status'], data.get('issue'), data['seats'],
             data.get('bus_seats', 12), 12, data.get('admin_id'),
             data.get('airline_id'), data['source'],
             CITY_CODES.get(data['source'], data['source'][:3].upper()),
             CITY_CODES.get(data['destination'], data['destination'][:3].upper()),
             data.get('flight_no') or f"SB-{100 + int(flight_id)}",
             data.get('stops', 0)))
        conn.commit()
        return flight_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_flight(flight_id, data):
    conn = init_db()
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE Flight SET arrival=%s, departure=%s, destination=%s, source=%s, "
            "airline=%s, seats=%s, duration=%s, price=%s, status=%s, issue=%s, "
            "city=%s, source_code=%s, dest_code=%s, flight_no=%s, stops=%s "
            "WHERE flight_id=%s",
            (data['arrival'], data['departure'], data['destination'], data['source'],
             data['airline'], data['seats'], data['duration'], data['price'],
             data['status'], data.get('issue'), data['source'],
             CITY_CODES.get(data['source'], data['source'][:3].upper()),
             CITY_CODES.get(data['destination'], data['destination'][:3].upper()),
             data.get('flight_no'), data.get('stops', 0), flight_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def delete_flight(flight_id):
    conn = init_db()
    try:
        cur = conn.cursor()
        for table in ('Staff_Flight', 'Airport_Flight', 'Flight_Passenger',
                      'Flight_Payment', 'Ticket', 'Payment'):
            cur.execute(f"DELETE FROM {table} WHERE flight_id = %s", (flight_id,))
        cur.execute("UPDATE Passenger_Profile SET flight_id=NULL WHERE flight_id=%s",
                    (flight_id,))
        cur.execute("DELETE FROM Flight WHERE flight_id = %s", (flight_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def assign_staff_to_flight(staff_id, flight_id):
    conn = init_db()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM Staff_Flight WHERE staff_id=%s AND flight_id=%s",
                    (staff_id, flight_id))
        if cur.fetchone()[0]:
            raise ValueError('That staff member is already assigned to this flight.')
        cur.execute("INSERT INTO Staff_Flight (staff_id, flight_id) VALUES (%s,%s)",
                    (staff_id, flight_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_all_staff():
    return _rows("SELECT * FROM Staff ORDER BY staff_id")


def add_airline(name, seats, airline_id=None):
    conn = init_db()
    try:
        cur = conn.cursor()
        airline_id = airline_id or _next_id(cur, 'Airline', 'airline_id')
        cur.execute("INSERT INTO Airline (airline_id, name, seats) VALUES (%s,%s,%s)",
                    (airline_id, name, seats))
        conn.commit()
        return airline_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_all_airlines():
    return _rows("SELECT airline_id, name, seats FROM Airline ORDER BY name")


def add_city(city_name):
    conn = init_db()
    try:
        cur = conn.cursor()
        cur.execute("INSERT INTO Cities (city) VALUES (%s)", (city_name,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_all_cities():
    return [{'city': c['city'], 'code': CITY_CODES.get(c['city'], c['city'][:3].upper())}
            for c in _rows("SELECT * FROM Cities ORDER BY city")]


def add_airport(name, city, country, code, airport_id=None):
    conn = init_db()
    try:
        cur = conn.cursor()
        airport_id = airport_id or _next_id(cur, 'Airport', 'airport_id')
        cur.execute("INSERT INTO Airport (airport_id, name, city, country, code) "
                    "VALUES (%s,%s,%s,%s,%s)", (airport_id, name, city, country, code))
        conn.commit()
        return airport_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_all_airports():
    return _rows("SELECT airport_id, name AS airport_name, city, country, code "
                 "FROM Airport ORDER BY city, name")


def get_admin_bookings():
    rows = _rows(
        "SELECT t.ticket_id, t.pnr, t.seat_no, t.cost, t.class, "
        "COALESCE(t.status,'Booked') AS ticket_status, t.passenger_name, "
        "u.username, u.email, f.flight_no, f.airline, f.source, f.destination, "
        "f.source_code, f.dest_code, f.departure FROM Ticket t "
        "JOIN Flight f ON f.flight_id=t.flight_id JOIN Users u ON u.user_id=t.user_id "
        "ORDER BY t.ticket_id DESC")
    for r in rows:
        r['departure_dt'] = parse_dt(r['departure'])
        r['cost'] = float(r['cost'] or 0)
    return rows


def get_admin_users():
    rows = _rows(
        "SELECT u.user_id, u.username, u.email, COALESCE(l.points,0) AS points, "
        "COUNT(t.ticket_id) AS bookings FROM Users u "
        "LEFT JOIN LoyaltyProgram l ON l.user_id=u.user_id "
        "LEFT JOIN Ticket t ON t.user_id=u.user_id "
        "GROUP BY u.user_id, u.username, u.email, l.points ORDER BY u.user_id")
    for r in rows:
        r['tier_level'] = tier_for_points(r['points'])
    return rows


# ----------------------------------------------------------------- analytics
def get_flight_status_counts():
    return _rows("SELECT status, COUNT(*) AS count FROM Flight GROUP BY status "
                 "ORDER BY status")


def _route_rows(extra_select, order_by):
    rows = _rows(
        f"SELECT f.source, f.destination, f.source_code, f.dest_code, {extra_select} "
        "FROM Flight f JOIN Ticket t ON t.flight_id=f.flight_id "
        "WHERE COALESCE(t.status,'Booked') != 'Cancelled' "
        f"GROUP BY f.source, f.destination, f.source_code, f.dest_code "
        f"ORDER BY {order_by} DESC LIMIT 8")
    for r in rows:
        r['route'] = f"{r.get('source_code') or r['source']} → {r.get('dest_code') or r['destination']}"
        r['route_cities'] = f"{r['source']} → {r['destination']}"
    return rows


def get_bookings_per_route():
    return _route_rows("COUNT(t.ticket_id) AS bookings", "bookings")


def get_revenue_per_route():
    rows = _route_rows("SUM(t.cost) AS revenue, COUNT(t.ticket_id) AS bookings", "revenue")
    for r in rows:
        r['revenue'] = float(r['revenue'] or 0)
    return rows


def get_revenue_per_airline():
    rows = _rows(
        "SELECT f.airline, SUM(t.cost) AS revenue, COUNT(t.ticket_id) AS bookings "
        "FROM Flight f JOIN Ticket t ON t.flight_id=f.flight_id "
        "WHERE COALESCE(t.status,'Booked') != 'Cancelled' "
        "GROUP BY f.airline ORDER BY revenue DESC")
    for r in rows:
        r['revenue'] = float(r['revenue'] or 0)
    return rows


def get_loyalty_tier_counts():
    counts = {}
    for r in _rows("SELECT points FROM LoyaltyProgram"):
        tier = tier_for_points(r['points'])
        counts[tier] = counts.get(tier, 0) + 1
    return [{'tier_level': t, 'count': counts[t]}
            for t in ('Bronze', 'Silver', 'Gold', 'Platinum') if t in counts]


def get_class_booking_counts():
    return _rows("SELECT class, COUNT(*) AS count FROM Ticket "
                 "WHERE COALESCE(status,'Booked') != 'Cancelled' GROUP BY class")


def get_analytics_summary():
    tickets = _rows("SELECT cost, COALESCE(status,'Booked') AS status FROM Ticket")
    active = [t for t in tickets if t['status'] != 'Cancelled']
    flights = [enrich_flight(f) for f in _rows("SELECT * FROM Flight ORDER BY departure")]
    load = []
    for f in flights:
        pct = round(100 * f['occupied_count'] / f['capacity'], 1) if f['capacity'] else 0
        load.append({'flight_no': f['flight_no'], 'airline': f['airline'],
                     'route': f"{f['source_code']} → {f['dest_code']}",
                     'departure_dt': f['departure_dt'], 'status': f['status'],
                     'occupied': f['occupied_count'], 'capacity': f['capacity'],
                     'load_factor': pct, 'seats_left': f['seats_left']})
    avg_load = round(sum(x['load_factor'] for x in load) / len(load), 1) if load else 0
    return {
        'total_revenue': round(sum(float(t['cost'] or 0) for t in active), 2),
        'total_bookings': len(active),
        'cancelled_bookings': len(tickets) - len(active),
        'total_users': len(_rows("SELECT user_id FROM Users")),
        'total_flights': len(flights),
        'avg_load_factor': avg_load,
        'load_factor': sorted(load, key=lambda x: -x['load_factor'])[:10],
    }
