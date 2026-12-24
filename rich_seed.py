"""Rich, idempotent demo data for SkyBook.

Called once per process from config._ensure_schema (both SQLite demo and
MySQL modes, after the Neon restore-on-boot in SQLite mode). It fills the
demo so every screen looks lived-in:

- 24 demo users (6 original + 18 Indian names) with demo-pattern
  passwords, passenger profiles and varied loyalty points/tiers.
- 90 extra flights (60 upcoming + 30 past) across 20 Indian cities /
  airports and 5 airlines, on top of the original 30 flights.
- ~160 seeded tickets in ~115 PNR groups (past + upcoming; Booked,
  Checked-in, Cancelled and Refunded; Economy/Business; seats, fares,
  loyalty points, gates and 90% refunds) with a Payment row per PNR.
- Staff/airport/flight-passenger links, baggage and meals for
  checked-in passengers, and feedback rows.

Idempotency / safety rules:
- Managed rows carry a stable ``seed_key`` (flights, tickets, payments);
  users are matched by email, reference data by name/code. Re-running
  inserts only what is missing, so redeploys/restores never duplicate.
- Existing rows are never overwritten except managed flight
  departure/arrival, which are re-dated relative to today (IST) on each
  boot so there is always a past/upcoming mix. A booking the demo user
  cancelled or checked in stays that way; loyalty points and passwords
  are never reset.
- All dates/times are Asia/Kolkata wall times, matching the rest of the
  app. Seeded passwords are demo plaintext like the original seed and
  migrate to Werkzeug hashes on first login.
"""
import random
from datetime import timedelta

# (username, first, last, email, password, loyalty points, dob)
NEW_USERS = [
    ('priya.sharma', 'Priya', 'Sharma', 'priya@example.com', 'priya123', 1850, '1995-03-14'),
    ('rohan.mehta', 'Rohan', 'Mehta', 'rohan@example.com', 'rohan123', 1320, '1992-07-02'),
    ('sneha.patil', 'Sneha', 'Patil', 'sneha@example.com', 'sneha123', 940, '1997-11-21'),
    ('arjun.nair', 'Arjun', 'Nair', 'arjun@example.com', 'arjun123', 420, '1994-01-30'),
    ('kavya.reddy', 'Kavya', 'Reddy', 'kavya@example.com', 'kavya123', 1610, '1996-05-17'),
    ('vikram.singh', 'Vikram', 'Singh', 'vikram@example.com', 'vikram123', 780, '1989-09-08'),
    ('ananya.iyer', 'Ananya', 'Iyer', 'ananya@example.com', 'ananya123', 1150, '1998-02-11'),
    ('rahul.verma', 'Rahul', 'Verma', 'rahul@example.com', 'rahul123', 260, '1993-12-05'),
    ('meera.joshi', 'Meera', 'Joshi', 'meera@example.com', 'meera123', 620, '1991-06-19'),
    ('aditya.rao', 'Aditya', 'Rao', 'aditya@example.com', 'aditya123', 1480, '1990-10-23'),
    ('isha.kapoor', 'Isha', 'Kapoor', 'isha@example.com', 'isha123', 90, '1999-04-27'),
    ('karan.malhotra', 'Karan', 'Malhotra', 'karan@example.com', 'karan123', 2010, '1988-08-15'),
    ('divya.menon', 'Divya', 'Menon', 'divya@example.com', 'divya123', 540, '1995-01-09'),
    ('nikhil.bose', 'Nikhil', 'Bose', 'nikhil@example.com', 'nikhil123', 310, '1992-03-31'),
    ('pooja.gupta', 'Pooja', 'Gupta', 'pooja@example.com', 'pooja123', 1080, '1994-07-14'),
    ('sanjay.kulkarni', 'Sanjay', 'Kulkarni', 'sanjay@example.com', 'sanjay123', 860, '1987-11-03'),
    ('rhea.dsouza', 'Rhea', 'Dsouza', 'rhea@example.com', 'rhea123', 175, '1997-09-26'),
    ('manoj.pillai', 'Manoj', 'Pillai', 'manoj@example.com', 'manoj123', 1290, '1990-05-06'),
]

# Full names for the original six users (profiles already exist in the
# base seed; used for passenger names on seeded tickets).
ORIGINAL_NAMES = {
    'alice@example.com': 'Alice Brown',
    'bob@example.com': 'Bob Smith',
    'charlie@example.com': 'Charlie Davis',
    'david@example.com': 'David Miller',
    'eve@example.com': 'Eve Wilson',
    'frank@example.com': 'Frank Harris',
}

AIRPORTS = [
    ('Chhatrapati Shivaji Maharaj Intl', 'Mumbai', 'BOM'),
    ('Indira Gandhi Intl', 'Delhi', 'DEL'),
    ('Kempegowda Intl', 'Bengaluru', 'BLR'),
    ('Chennai Intl', 'Chennai', 'MAA'),
    ('Mangaluru Intl', 'Mangaluru', 'IXE'),
    ('Rajiv Gandhi Intl', 'Hyderabad', 'HYD'),
    ('Goa Intl (Dabolim)', 'Goa', 'GOI'),
    ('Cochin Intl', 'Kochi', 'COK'),
    ('Pune Airport', 'Pune', 'PNQ'),
    ('Netaji Subhas Chandra Bose Intl', 'Kolkata', 'CCU'),
    ('Sardar Vallabhbhai Patel Intl', 'Ahmedabad', 'AMD'),
    ('Jaipur Intl', 'Jaipur', 'JAI'),
    ('Chaudhary Charan Singh Intl', 'Lucknow', 'LKO'),
    ('Trivandrum Intl', 'Thiruvananthapuram', 'TRV'),
    ('Coimbatore Intl', 'Coimbatore', 'CJB'),
    ('Devi Ahilyabai Holkar Intl', 'Indore', 'IDR'),
    ('Lokpriya Gopinath Bordoloi Intl', 'Guwahati', 'GAU'),
    ('Biju Patnaik Intl', 'Bhubaneswar', 'BBI'),
    ('Shaheed Bhagat Singh Intl', 'Chandigarh', 'IXC'),
    ('Dr Babasaheb Ambedkar Intl', 'Nagpur', 'NAG'),
]

# (source, destination, duration hours, base fare INR, stops, via)
ROUTES = [
    ('Mangaluru', 'Bengaluru', 1.17, 2799, 0, None),
    ('Bengaluru', 'Mangaluru', 1.17, 2999, 0, None),
    ('Mangaluru', 'Mumbai', 1.50, 4199, 0, None),
    ('Mumbai', 'Mangaluru', 1.50, 4399, 0, None),
    ('Mumbai', 'Delhi', 2.17, 5299, 0, None),
    ('Delhi', 'Mumbai', 2.25, 5499, 0, None),
    ('Bengaluru', 'Chennai', 1.08, 3199, 0, None),
    ('Chennai', 'Bengaluru', 1.08, 3399, 0, None),
    ('Delhi', 'Bengaluru', 2.83, 6299, 0, None),
    ('Bengaluru', 'Delhi', 2.83, 6499, 0, None),
    ('Mumbai', 'Bengaluru', 1.75, 4599, 0, None),
    ('Bengaluru', 'Mumbai', 1.75, 4799, 0, None),
    ('Delhi', 'Hyderabad', 2.17, 5099, 0, None),
    ('Hyderabad', 'Delhi', 2.17, 5299, 0, None),
    ('Mumbai', 'Goa', 1.17, 3499, 0, None),
    ('Goa', 'Mumbai', 1.17, 3699, 0, None),
    ('Kochi', 'Bengaluru', 1.25, 3099, 0, None),
    ('Bengaluru', 'Kochi', 1.25, 3299, 0, None),
    ('Hyderabad', 'Chennai', 1.25, 3299, 0, None),
    ('Chennai', 'Hyderabad', 1.25, 3499, 0, None),
    ('Pune', 'Delhi', 2.08, 5199, 0, None),
    ('Delhi', 'Pune', 2.08, 5399, 0, None),
    ('Kolkata', 'Delhi', 2.42, 5699, 0, None),
    ('Delhi', 'Kolkata', 2.42, 5499, 0, None),
    ('Ahmedabad', 'Mumbai', 1.25, 2899, 0, None),
    ('Mumbai', 'Ahmedabad', 1.25, 3099, 0, None),
    ('Jaipur', 'Delhi', 1.00, 2799, 0, None),
    ('Delhi', 'Jaipur', 1.00, 2999, 0, None),
    ('Lucknow', 'Delhi', 1.17, 3199, 0, None),
    ('Delhi', 'Lucknow', 1.17, 3399, 0, None),
    ('Thiruvananthapuram', 'Bengaluru', 1.42, 3599, 0, None),
    ('Bengaluru', 'Thiruvananthapuram', 1.42, 3799, 0, None),
    ('Chennai', 'Delhi', 2.75, 6199, 0, None),
    ('Delhi', 'Chennai', 2.75, 5999, 0, None),
    ('Kochi', 'Mumbai', 2.00, 4799, 0, None),
    ('Mumbai', 'Kochi', 2.00, 4999, 0, None),
    ('Hyderabad', 'Bengaluru', 1.25, 3399, 0, None),
    ('Bengaluru', 'Hyderabad', 1.25, 3599, 0, None),
    ('Pune', 'Bengaluru', 1.50, 3899, 0, None),
    ('Goa', 'Bengaluru', 1.25, 3399, 0, None),
    ('Kolkata', 'Bengaluru', 2.50, 5799, 0, None),
    ('Bengaluru', 'Kolkata', 2.50, 5999, 0, None),
    ('Ahmedabad', 'Delhi', 1.50, 4299, 0, None),
    ('Jaipur', 'Mumbai', 1.75, 4499, 0, None),
    ('Lucknow', 'Mumbai', 2.17, 5299, 0, None),
    ('Coimbatore', 'Chennai', 1.17, 2999, 0, None),
    ('Chennai', 'Coimbatore', 1.17, 3199, 0, None),
    ('Coimbatore', 'Bengaluru', 1.00, 2799, 0, None),
    ('Indore', 'Delhi', 1.50, 4199, 0, None),
    ('Delhi', 'Indore', 1.50, 4399, 0, None),
    ('Indore', 'Mumbai', 1.25, 3599, 0, None),
    ('Guwahati', 'Kolkata', 1.25, 3499, 0, None),
    ('Kolkata', 'Guwahati', 1.25, 3699, 0, None),
    ('Guwahati', 'Delhi', 2.50, 5999, 0, None),
    ('Bhubaneswar', 'Kolkata', 1.08, 2999, 0, None),
    ('Bhubaneswar', 'Delhi', 2.17, 5299, 0, None),
    ('Chandigarh', 'Delhi', 1.00, 2899, 0, None),
    ('Delhi', 'Chandigarh', 1.00, 3099, 0, None),
    ('Nagpur', 'Mumbai', 1.50, 3899, 0, None),
    ('Nagpur', 'Delhi', 1.75, 4499, 0, None),
    ('Hyderabad', 'Goa', 1.25, 3499, 0, None),
    ('Mumbai', 'Pune', 0.83, 2499, 0, None),
    ('Kochi', 'Chennai', 1.42, 3599, 0, None),
    ('Thiruvananthapuram', 'Chennai', 1.25, 3299, 0, None),
    ('Mangaluru', 'Delhi', 3.50, 6499, 1, 'Bengaluru'),
    ('Mangaluru', 'Chennai', 2.50, 3899, 1, 'Bengaluru'),
    ('Kochi', 'Delhi', 3.17, 6799, 0, None),
    ('Goa', 'Delhi', 2.58, 5899, 0, None),
    ('Pune', 'Hyderabad', 1.25, 3499, 0, None),
    ('Ahmedabad', 'Bengaluru', 2.08, 5299, 0, None),
]

AIRLINES = ['IndiGo', 'Air India', 'Akasa Air', 'Air India Express', 'SpiceJet']
DEPART_TIMES = ['05:55', '06:35', '07:10', '08:05', '09:20', '10:15', '11:40',
                '12:30', '13:45', '14:55', '15:50', '16:35', '17:45', '18:30',
                '19:15', '20:05', '20:50', '21:35']
UPCOMING_OFFSETS = ([1] * 8 + [2] * 6 + [3] * 5 + [4] * 5 + [5] * 4
                    + [6] * 4 + [7] * 4
                    + [8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 21, 22,
                       25, 28, 30, 31, 35, 38, 42, 45, 50, 55])
PAST_OFFSETS = [-1, -2, -2, -3, -4, -5, -6, -7, -8, -9, -10, -12, -14, -16,
                -18, -20, -22, -25, -28, -31, -34, -37, -40, -43, -46, -49,
                -52, -55, -58, -60]
COMPANIONS = ['Asha Sharma', 'Vivek Nair', 'Neha Gupta', 'Suresh Patil',
              'Lakshmi Rao', 'Deepak Singh', 'Farah Khan', 'Joseph Dsouza',
              'Kavitha Menon', 'Ravi Kumar', 'Sunita Verma', 'Imran Sheikh',
              'Geeta Joshi', 'Arun Pillai', 'Ritu Kapoor', 'Mohan Reddy',
              'Sara Thomas', 'Naveen Bose', 'Priyanka Iyer', 'Rahul Dsouza']
CARD_LAST4 = [1111, 4242, 5555, 6011, 3782, 1005, 2222, 9012]
FEEDBACK = [
    ('alice@example.com', 'Smooth booking and check-in', 'Comfortable seats', 'On-time departure', 5),
    ('priya@example.com', 'Seat map was easy to use', 'Good legroom', 'Quick boarding', 5),
    ('rohan@example.com', 'Fair fares to Delhi', 'Clean cabin', 'Slight delay but informed', 4),
    ('sneha@example.com', 'Loved the loyalty discount', 'Friendly crew', 'On-time', 5),
    ('kavya@example.com', 'QR boarding pass worked well', 'Tasty meal', 'On-time', 5),
    ('vikram@example.com', 'Easy cancellation and refund', 'Decent seats', 'Boarding was orderly', 4),
    ('ananya@example.com', 'Great Mangaluru connection', 'Comfortable', 'On-time', 5),
    ('meera@example.com', 'Simple web check-in', 'Good baggage handling', 'On-time', 4),
    ('karan@example.com', 'Business class worth it', 'Priority boarding', 'On-time', 5),
    ('divya@example.com', 'Clear fare breakup', 'Polite staff', 'Minor delay', 4),
    ('pooja@example.com', 'Booked for family easily', 'Kids enjoyed it', 'On-time', 5),
    ('manoj@example.com', 'Reliable Kochi route', 'Good legroom', 'On-time', 4),
]


def _flight_plan(city_codes, airline_seats, airline_prefix):
    """Deterministic list of 90 managed flights (60 upcoming, 30 past)."""
    plan = []
    offsets = UPCOMING_OFFSETS + PAST_OFFSETS
    for i, offset in enumerate(offsets):
        src, dst, duration, base_price, stops, via = ROUTES[i % len(ROUTES)]
        airline = AIRLINES[(i * 2 + (1 if offset < 0 else 0)) % len(AIRLINES)]
        price = base_price + ((i * 137) % 900) - 300
        price = int(round(price / 100.0)) * 100 - 1  # ...99 fares
        if offset < 0:
            status = 'Cancelled' if i % 15 == 14 else 'Completed'
            issue = ('Cancelled due to weather at destination'
                     if status == 'Cancelled' else None)
        elif i % 23 == 22:
            status, issue = 'Cancelled', 'Cancelled due to operational reasons'
        elif i % 17 == 16:
            status, issue = 'Delayed', 'Delayed due to operational reasons'
        else:
            status, issue = 'Scheduled', None
        if stops and not issue:
            issue = f'1 stop via {via}'
        plan.append({
            'seed_key': f'rich-flight-{i + 1:03d}',
            'source': src, 'destination': dst, 'airline': airline,
            'time': DEPART_TIMES[(i * 5) % len(DEPART_TIMES)],
            'duration': duration, 'price': float(price), 'status': status,
            'issue': issue, 'stops': stops, 'offset': offset,
            'seats': airline_seats.get(airline, 180),
            'flight_no': f"{airline_prefix.get(airline, 'SB')}-{701 + i}",
            'source_code': city_codes.get(src, src[:3].upper()),
            'dest_code': city_codes.get(dst, dst[:3].upper()),
        })
    return plan


def _booking_plan(flights):
    """Deterministic PNR groups over the managed flights."""
    rng = random.Random(20261224)
    emails = list(ORIGINAL_NAMES) + [u[3] for u in NEW_USERS]
    # Alice (the demo login) appears extra often so My Bookings is full.
    pool = emails + ['alice@example.com'] * 3 + ['priya@example.com',
                                                 'rohan@example.com']
    groups = []
    for idx, flight in enumerate(flights):
        if flight['offset'] < 0:
            n_groups = [2, 2, 3, 1, 2, 2, 1, 3][idx % 8]
        elif idx % 5 == 4:
            n_groups = 0  # leave some upcoming flights with no bookings yet
        else:
            n_groups = [1, 2, 1, 2, 1, 1, 2, 1][idx % 8]
        for _ in range(n_groups):
            size = rng.choices([1, 2, 3], weights=[70, 22, 8])[0]
            travel_class = 'Business' if rng.random() < 0.18 else 'Economy'
            roll = rng.random()
            if flight['status'] == 'Cancelled':
                status = 'Refunded' if roll < 0.7 else 'Cancelled'
            elif flight['offset'] < 0:
                status = ('Checked-in' if roll < 0.75 else
                          'Booked' if roll < 0.85 else
                          'Cancelled' if roll < 0.93 else 'Refunded')
            elif flight['offset'] <= 2 and flight['status'] == 'Scheduled':
                status = ('Checked-in' if roll < 0.35 else
                          'Booked' if roll < 0.90 else
                          'Cancelled' if roll < 0.95 else 'Refunded')
            else:
                status = ('Booked' if roll < 0.85 else
                          'Cancelled' if roll < 0.93 else 'Refunded')
            groups.append({
                'flight': flight,
                'email': pool[len(groups) % len(pool)],
                'size': size, 'class': travel_class, 'status': status,
                'discount': rng.random() < 0.12,
            })
    # Guarantee Alice's history shows every state and class.
    alice_up = [g for g in groups if g['email'] == 'alice@example.com'
                and g['flight']['offset'] > 0
                and g['flight']['status'] == 'Scheduled']
    alice_past = [g for g in groups if g['email'] == 'alice@example.com'
                  and g['flight']['offset'] < 0]
    if alice_past:
        alice_past[0]['status'] = 'Checked-in'
    soon = [g for g in alice_up if g['flight']['offset'] <= 2]
    later = [g for g in alice_up if g['flight']['offset'] > 2]
    if soon:
        soon[0]['status'] = 'Checked-in'
    if len(later) > 2:
        later[0]['status'] = 'Booked'
        later[0]['class'] = 'Business'
        later[0]['discount'] = True
        later[1]['status'] = 'Cancelled'
        later[2]['status'] = 'Refunded'
    for i, group in enumerate(groups):
        group['pnr'] = f'R{10001 + i}'
        group['seed_key'] = f'rich-payment-{i + 1:03d}'
    return groups


def _next_id(cur, table, column):
    cur.execute(f'SELECT MAX({column}) FROM {table}')
    value = cur.fetchone()[0]
    return int(value) + 1 if value else 1


def seed_rich_data(cur, *, now, city_codes, airline_seats, airline_prefix,
                   tier_for_points, pseudo_occupied):
    """Insert/refresh the rich demo data. Caller commits. ``now`` is the
    current Asia/Kolkata wall time (naive)."""
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)

    # ---- reference data: airlines, cities, airports -------------------
    cur.execute('SELECT airline_id, name FROM Airline')
    airline_ids = {name: aid for aid, name in cur.fetchall()}
    next_airline = _next_id(cur, 'Airline', 'airline_id')
    for name, seats in airline_seats.items():
        if name not in airline_ids:
            cur.execute('INSERT INTO Airline (airline_id, name, seats) '
                        'VALUES (%s,%s,%s)', (next_airline, name, seats))
            airline_ids[name] = next_airline
            next_airline += 1
    cur.execute('SELECT city FROM Cities')
    cities = {r[0] for r in cur.fetchall()}
    for city in city_codes:
        if city not in cities:
            cur.execute('INSERT INTO Cities (city) VALUES (%s)', (city,))
    cur.execute('SELECT airport_id, code FROM Airport')
    airport_ids = {code: aid for aid, code in cur.fetchall() if code}
    next_airport = _next_id(cur, 'Airport', 'airport_id')
    for name, city, code in AIRPORTS:
        if code not in airport_ids:
            cur.execute('INSERT INTO Airport (airport_id, name, city, '
                        'country, code) VALUES (%s,%s,%s,%s,%s)',
                        (next_airport, name, city, 'India', code))
            airport_ids[code] = next_airport
            next_airport += 1

    # ---- users, loyalty, passenger profiles ---------------------------
    cur.execute('SELECT user_id, email FROM Users')
    user_ids = {(email or '').lower(): uid for uid, email in cur.fetchall()}
    cur.execute('SELECT user_id FROM LoyaltyProgram')
    loyalty_users = {r[0] for r in cur.fetchall()}
    cur.execute('SELECT passenger_id, user_id FROM Passenger_Profile '
                'ORDER BY passenger_id')
    profile_ids = {}
    for pid, uid in cur.fetchall():
        profile_ids.setdefault(uid, pid)
    next_user = _next_id(cur, 'Users', 'user_id')
    next_loyalty = _next_id(cur, 'LoyaltyProgram', 'loyalty_id')
    next_profile = _next_id(cur, 'Passenger_Profile', 'passenger_id')
    names = dict(ORIGINAL_NAMES)
    for username, first, last, email, password, points, dob in NEW_USERS:
        names[email] = f'{first} {last}'
        uid = user_ids.get(email)
        if uid is None:
            uid = next_user
            next_user += 1
            cur.execute('INSERT INTO Users (user_id, username, email, '
                        'password, loyalty_id) VALUES (%s,%s,%s,%s,%s)',
                        (uid, username, email, password, next_loyalty))
            user_ids[email] = uid
        if uid not in loyalty_users:
            cur.execute('INSERT INTO LoyaltyProgram (loyalty_id, user_id, '
                        'points, tier_level) VALUES (%s,%s,%s,%s)',
                        (next_loyalty, uid, points, tier_for_points(points)))
            loyalty_users.add(uid)
            next_loyalty += 1
        if uid not in profile_ids:
            cur.execute('INSERT INTO Passenger_Profile (passenger_id, '
                        'user_id, flight_id, mobile, dob, f_name, m_name, '
                        'l_name) VALUES (%s,%s,NULL,NULL,%s,%s,NULL,%s)',
                        (next_profile, uid, dob, first, last))
            profile_ids[uid] = next_profile
            next_profile += 1
    # Profiles/loyalty for any pre-existing user missing them (e.g. the
    # original six on a partially-seeded MySQL database).
    for email, uid in list(user_ids.items()):
        if uid not in loyalty_users:
            cur.execute('INSERT INTO LoyaltyProgram (loyalty_id, user_id, '
                        'points, tier_level) VALUES (%s,%s,0,%s)',
                        (next_loyalty, uid, tier_for_points(0)))
            loyalty_users.add(uid)
            next_loyalty += 1
        if uid not in profile_ids:
            first = names.get(email, email.split('@')[0]).split()[0]
            cur.execute('INSERT INTO Passenger_Profile (passenger_id, '
                        'user_id, f_name) VALUES (%s,%s,%s)',
                        (next_profile, uid, first))
            profile_ids[uid] = next_profile
            next_profile += 1

    # ---- flights: insert missing, re-date managed relative to IST -----
    flights = _flight_plan(city_codes, airline_seats, airline_prefix)
    cur.execute('SELECT flight_id, seed_key, duration FROM Flight '
                'WHERE seed_key IS NOT NULL')
    existing_flights = {key: (fid, dur) for fid, key, dur in cur.fetchall()}
    next_flight = _next_id(cur, 'Flight', 'flight_id')
    for flight in flights:
        hour, minute = (int(p) for p in flight['time'].split(':'))
        departure = today + timedelta(days=flight['offset'], hours=hour,
                                      minutes=minute)
        flight['departure_dt'] = departure
        if flight['seed_key'] in existing_flights:
            fid, stored_duration = existing_flights[flight['seed_key']]
            duration = float(stored_duration or flight['duration'])
            arrival = departure + timedelta(minutes=int(duration * 60))
            cur.execute('UPDATE Flight SET departure=%s, arrival=%s '
                        'WHERE flight_id=%s',
                        (departure.strftime('%Y-%m-%d %H:%M:%S'),
                         arrival.strftime('%Y-%m-%d %H:%M:%S'), fid))
            flight['flight_id'] = fid
            continue
        arrival = departure + timedelta(minutes=int(flight['duration'] * 60))
        fid = next_flight
        next_flight += 1
        cur.execute(
            'INSERT INTO Flight (flight_id, arrival, departure, destination,'
            ' source, airline, seats, duration, price, status, issue,'
            ' last_seat, bus_seats, last_bus_seat, admin_id, airline_id,'
            ' city, source_code, dest_code, flight_no, stops, seed_key)'
            ' VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'
            '%s,%s,%s,%s)',
            (fid, arrival.strftime('%Y-%m-%d %H:%M:%S'),
             departure.strftime('%Y-%m-%d %H:%M:%S'), flight['destination'],
             flight['source'], flight['airline'], flight['seats'],
             flight['duration'], flight['price'], flight['status'],
             flight['issue'], flight['seats'], 12, 12, None,
             airline_ids.get(flight['airline']), flight['source'],
             flight['source_code'], flight['dest_code'], flight['flight_no'],
             flight['stops'], flight['seed_key']))
        flight['flight_id'] = fid

    # ---- tickets + payments -------------------------------------------
    cur.execute('SELECT seed_key, seat_no, cost FROM Ticket '
                'WHERE seed_key IS NOT NULL')
    existing_tickets = {r[0]: (r[1], float(r[2] or 0)) for r in cur.fetchall()}
    cur.execute('SELECT seed_key FROM Payment WHERE seed_key IS NOT NULL')
    existing_payments = {r[0] for r in cur.fetchall()}
    cur.execute('SELECT flight_id, seat_no FROM Ticket')
    taken_seats = {}
    for fid, seat in cur.fetchall():
        taken_seats.setdefault(fid, set()).add(str(seat or '').upper())
    next_ticket = _next_id(cur, 'Ticket', 'ticket_id')
    next_payment = _next_id(cur, 'Payment', 'payment_id')
    rng = random.Random(20261224)
    ticket_no = 0
    new_ticket_rows = []  # (ticket_id, passenger_id, flight_id, status)
    for group_idx, group in enumerate(_booking_plan(flights)):
        flight = group['flight']
        uid = user_ids.get(group['email'])
        if uid is None:
            ticket_no += group['size']
            continue
        rows = max(1, flight['seats'] // 6)
        group_costs = []
        for member in range(group['size']):
            ticket_no += 1
            seed_key = f'rich-ticket-{ticket_no:03d}'
            if seed_key in existing_tickets:
                # Already seeded (maybe cancelled/checked-in by the demo
                # user since): keep its seat/cost, never resurrect it.
                group_costs.append(existing_tickets[seed_key][1])
                continue
            if group['class'] == 'Business':
                candidate_rows = [1, 2]
            else:
                candidate_rows = list(range(3, rows + 1))
                rng.shuffle(candidate_rows)
            seat = None
            for row in candidate_rows:
                letters = list('ABCDEF')
                rng.shuffle(letters)
                for letter in letters:
                    label = f'{row}{letter}'
                    if label in taken_seats.get(flight['flight_id'], set()):
                        continue
                    if pseudo_occupied(flight['flight_no'], label,
                                       flight['departure_dt'], now):
                        continue
                    seat = label
                    break
                if seat:
                    break
            if seat is None:  # cabin full of pseudo-occupancy; skip member
                continue
            taken_seats.setdefault(flight['flight_id'], set()).add(seat)
            row = int(seat[:-1])
            if row <= 2:
                cost = round(flight['price'] * 2.2, 2)
            elif row in (3, 4, 5):
                cost = round(flight['price'] + 499, 2)
            else:
                cost = float(flight['price'])
            if group['discount']:
                cost = round(cost * 0.9, 2)
            group_costs.append(cost)
            passenger_name = (names.get(group['email'], group['email'])
                              if member == 0 else
                              COMPANIONS[(group_idx + member) % len(COMPANIONS)])
            gate = None
            if group['status'] == 'Checked-in':
                fid = flight['flight_id']
                gate = f"{chr(65 + (fid % 4))}{1 + (fid * 7) % 24}"
            refund = (round(cost * 0.9, 2) if group['status'] in
                      ('Cancelled', 'Refunded') else None)
            cur.execute(
                'INSERT INTO Ticket (ticket_id, passenger_id, flight_id,'
                ' user_id, seat_no, cost, class, pnr, status,'
                ' discount_applied, points_earned, points_redeemed, gate,'
                ' refund_amount, passenger_name, seed_key)'
                ' VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)',
                (next_ticket, profile_ids[uid], flight['flight_id'], uid,
                 seat, cost, group['class'], group['pnr'], group['status'],
                 1 if group['discount'] else 0,
                 max(10, int(cost // 100)),
                 50 if (group['discount'] and member == 0) else 0,
                 gate, refund, passenger_name, seed_key))
            new_ticket_rows.append((next_ticket, profile_ids[uid],
                                    flight['flight_id'], group['status']))
            next_ticket += 1
        if group['seed_key'] not in existing_payments and group_costs:
            expiry = (today + timedelta(days=365 * (2 + group_idx % 3))
                      ).strftime('%Y-%m-%d')
            cur.execute(
                'INSERT INTO Payment (payment_id, card_no, user_id,'
                ' flight_id, expire_date, amount, seed_key)'
                ' VALUES (%s,%s,%s,%s,%s,%s,%s)',
                (next_payment, CARD_LAST4[group_idx % len(CARD_LAST4)], uid,
                 flight['flight_id'], expiry, round(sum(group_costs), 2),
                 group['seed_key']))
            new_ticket_rows.append(('payment', next_payment,
                                    flight['flight_id'], None))
            next_payment += 1

    # Payments for the original seeded tickets (they had none).
    cur.execute('SELECT ticket_id, user_id, flight_id, cost FROM Ticket '
                'WHERE seed_key IS NULL ORDER BY ticket_id')
    for tid, uid, fid, cost in cur.fetchall():
        key = f'rich-payment-existing-{tid}'
        if key in existing_payments:
            continue
        cur.execute('SELECT COUNT(*) FROM Payment WHERE user_id=%s AND '
                    'flight_id=%s AND amount=%s', (uid, fid, cost))
        if cur.fetchone()[0]:
            continue
        cur.execute('INSERT INTO Payment (payment_id, card_no, user_id,'
                    ' flight_id, expire_date, amount, seed_key)'
                    ' VALUES (%s,%s,%s,%s,%s,%s,%s)',
                    (next_payment, 1111, uid, fid,
                     (today + timedelta(days=730)).strftime('%Y-%m-%d'),
                     float(cost or 0), key))
        next_payment += 1

    # ---- link tables, baggage, meals, feedback ------------------------
    def _pairs(table, cols):
        cur.execute(f'SELECT {cols} FROM {table}')
        return {(r[0], r[1]) for r in cur.fetchall()}

    staff_links = _pairs('Staff_Flight', 'staff_id, flight_id')
    cur.execute('SELECT staff_id FROM Staff ORDER BY staff_id')
    staff_ids = [r[0] for r in cur.fetchall()]
    airport_links = _pairs('Airport_Flight', 'flight_id, airport_id')
    for i, flight in enumerate(flights):
        aid = airport_ids.get(flight['source_code'])
        if aid and (flight['flight_id'], aid) not in airport_links:
            cur.execute('INSERT INTO Airport_Flight (flight_id, airport_id) '
                        'VALUES (%s,%s)', (flight['flight_id'], aid))
        if staff_ids and i < 48:
            for j in (0, 3):
                sid = staff_ids[(i + j) % len(staff_ids)]
                if (sid, flight['flight_id']) not in staff_links:
                    cur.execute('INSERT INTO Staff_Flight (staff_id, '
                                'flight_id) VALUES (%s,%s)',
                                (sid, flight['flight_id']))
                    staff_links.add((sid, flight['flight_id']))

    passenger_tickets = _pairs('Passenger_Ticket', 'passenger_id, ticket_id')
    flight_passengers = _pairs('Flight_Passenger', 'flight_id, passenger_id')
    flight_payments = _pairs('Flight_Payment', 'flight_id, payment_id')
    cur.execute('SELECT ticket_id, passenger_id, flight_id, status FROM Ticket')
    all_tickets = cur.fetchall()
    for tid, pid, fid, status in all_tickets:
        if pid and (pid, tid) not in passenger_tickets:
            cur.execute('INSERT INTO Passenger_Ticket (passenger_id, '
                        'ticket_id) VALUES (%s,%s)', (pid, tid))
        if pid and (fid, pid) not in flight_passengers:
            cur.execute('INSERT INTO Flight_Passenger (flight_id, '
                        'passenger_id) VALUES (%s,%s)', (fid, pid))
            flight_passengers.add((fid, pid))
    cur.execute('SELECT payment_id, flight_id FROM Payment')
    for pay_id, fid in cur.fetchall():
        if (fid, pay_id) not in flight_payments:
            cur.execute('INSERT INTO Flight_Payment (flight_id, payment_id) '
                        'VALUES (%s,%s)', (fid, pay_id))

    cur.execute('SELECT ticket_id FROM Baggage')
    baggage_tickets = {r[0] for r in cur.fetchall()}
    next_baggage = _next_id(cur, 'Baggage', 'baggage_id')
    cur.execute('SELECT passenger_id FROM Meal')
    meal_passengers = {r[0] for r in cur.fetchall()}
    next_meal = _next_id(cur, 'Meal', 'meal_id')
    meals = [('Veg', 'Veg biryani, salad, gulab jamun'),
             ('Non-veg', 'Chicken curry, rice, brownie'),
             ('Jain', 'Jain thali, fruit cup'),
             ('Vegan', 'Quinoa bowl, fruit salad')]
    for tid, pid, fid, status in all_tickets:
        if status != 'Checked-in' or not pid:
            continue
        if tid not in baggage_tickets:
            cur.execute('INSERT INTO Baggage (baggage_id, passenger_id, '
                        'weight, dimensions, ticket_id) VALUES (%s,%s,%s,%s,%s)',
                        (next_baggage, pid, 12 + (tid % 12),
                         '70x45x25 cm', tid))
            next_baggage += 1
        if pid not in meal_passengers:
            meal_type, items = meals[pid % len(meals)]
            cur.execute('INSERT INTO Meal (meal_id, meal_type, meal_items, '
                        'passenger_id) VALUES (%s,%s,%s,%s)',
                        (next_meal, meal_type, items, pid))
            meal_passengers.add(pid)
            next_meal += 1

    cur.execute('SELECT email, q1 FROM Feedback')
    feedback_seen = {(r[0], r[1]) for r in cur.fetchall()}
    next_feedback = _next_id(cur, 'Feedback', 'feed_id')
    for email, q1, q2, q3, rate in FEEDBACK:
        if (email, q1) in feedback_seen or email not in user_ids:
            continue
        cur.execute('INSERT INTO Feedback (feed_id, email, q1, q2, q3, '
                    'rate, passenger_id) VALUES (%s,%s,%s,%s,%s,%s,%s)',
                    (next_feedback, email, q1, q2, q3, rate,
                     profile_ids.get(user_ids[email])))
        next_feedback += 1
