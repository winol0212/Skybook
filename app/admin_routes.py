import base64
import csv
import io
from datetime import datetime, timedelta

from flask import (Blueprint, Response, flash, jsonify, redirect,
                   render_template, request, session, url_for)

from app.models import (add_airline, add_airport, add_city, add_flight,
                        assign_staff_to_flight, delete_flight,
                        get_admin_bookings, get_admin_users, get_all_airlines,
                        get_all_airports, get_all_cities, get_all_flights,
                        get_all_staff, get_analytics_summary,
                        get_bookings_per_route, get_class_booking_counts,
                        get_flight_by_id, get_flight_status_counts,
                        get_loyalty_tier_counts, get_revenue_per_airline,
                        get_revenue_per_route, update_flight)
from config import CITY_CODES

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')
STATUSES = ('Scheduled', 'Delayed', 'Cancelled', 'Completed')


@admin_bp.before_request
def require_admin():
    """Every admin page requires a signed-in admin."""
    if not session.get('admin_id'):
        flash('Please log in as admin first.', 'warning')
        return redirect(url_for('admin_auth.login_admin'))


@admin_bp.route('/')
def admin_dashboard():
    source = request.args.get('source', '')
    destination = request.args.get('destination', '')
    flights = get_all_flights(source or None, destination or None)
    summary = get_analytics_summary()
    return render_template('admin/dashboard.html', flights=flights,
                           source=source, destination=destination, summary=summary)


def _flight_form_data():
    source = request.form.get('source', '').strip()
    destination = request.form.get('destination', '').strip()
    departure = request.form.get('departure', '').replace('T', ' ')
    if len(departure) == 16:
        departure += ':00'
    duration = float(request.form.get('duration') or 2)
    arrival = request.form.get('arrival', '').replace('T', ' ')
    if len(arrival) == 16:
        arrival += ':00'
    if not arrival and departure:
        dep_dt = datetime.strptime(departure, '%Y-%m-%d %H:%M:%S')
        arrival = (dep_dt + timedelta(minutes=int(duration * 60))).strftime(
            '%Y-%m-%d %H:%M:%S')
    seats = int(request.form.get('seats') or 180)
    seats = max(6, (seats // 6) * 6)
    status = request.form.get('status', 'Scheduled')
    if status not in STATUSES:
        status = 'Scheduled'
    flight_id = request.form.get('flight_id', '').strip()
    return {
        'flight_id': int(flight_id) if flight_id.isdigit() else None,
        'arrival': arrival, 'departure': departure, 'destination': destination,
        'source': source, 'airline': request.form.get('airline', '').strip(),
        'seats': seats, 'duration': duration,
        'price': float(request.form.get('price') or 0), 'status': status,
        'issue': request.form.get('issue', '').strip() or None,
        'bus_seats': 12, 'admin_id': session.get('admin_id'),
        'airline_id': None,
        'flight_no': request.form.get('flight_no', '').strip() or None,
        'stops': int(request.form.get('stops') or 0),
    }


def _validate_flight(data):
    if not data['source'] or not data['destination']:
        return 'Source and destination are required.'
    if data['source'].lower() == data['destination'].lower():
        return 'Source and destination cannot be the same.'
    if not data['airline'] or not data['departure'] or data['price'] <= 0:
        return 'Airline, departure and a positive price are required.'
    return None


@admin_bp.route('/add_flight', methods=['GET', 'POST'])
def add_flight_view():
    if request.method == 'POST':
        try:
            data = _flight_form_data()
            error = _validate_flight(data)
            if error:
                flash(error, 'error')
                return render_template('admin/add_flight.html', cities=sorted(CITY_CODES),
                                       airlines=get_all_airlines(), flight=data)
            add_flight(data)
            flash('Flight added successfully!', 'success')
            return redirect(url_for('admin.admin_dashboard'))
        except Exception as err:
            flash(f'Could not add flight: {err}', 'error')
    return render_template('admin/add_flight.html', cities=sorted(CITY_CODES),
                           airlines=get_all_airlines(), flight=None)


@admin_bp.route('/edit_flight/<int:flight_id>', methods=['GET', 'POST'])
def edit_flight_view(flight_id):
    flight = get_flight_by_id(flight_id)
    if not flight:
        flash('Flight not found.', 'error')
        return redirect(url_for('admin.admin_dashboard'))
    if request.method == 'POST':
        try:
            data = _flight_form_data()
            error = _validate_flight(data)
            if error:
                flash(error, 'error')
            else:
                update_flight(flight_id, data)
                flash(f"Flight {data['flight_no'] or flight_id} updated.", 'success')
                return redirect(url_for('admin.admin_dashboard'))
        except Exception as err:
            flash(f'Could not update flight: {err}', 'error')
        flight = get_flight_by_id(flight_id)
    return render_template('admin/edit_flight.html', flight=flight,
                           cities=sorted(CITY_CODES), airlines=get_all_airlines())


@admin_bp.route('/delete_flight/<int:flight_id>', methods=['POST'])
def delete_flight_view(flight_id):
    try:
        delete_flight(flight_id)
        flash(f'Flight {flight_id} deleted.', 'success')
    except Exception as err:
        flash(f'Could not delete flight: {err}', 'error')
    return redirect(url_for('admin.admin_dashboard'))


@admin_bp.route('/assign_staff/<int:flight_id>', methods=['GET', 'POST'])
def assign_staff_view(flight_id):
    flight = get_flight_by_id(flight_id)
    if request.method == 'POST':
        try:
            staff_id = int(request.form.get('staff_id'))
            assign_staff_to_flight(staff_id, flight_id)
            flash(f'Staff {staff_id} assigned to flight {flight_id}.', 'success')
            return redirect(url_for('admin.admin_dashboard'))
        except Exception as err:
            flash(f'Could not assign staff: {err}', 'error')
    return render_template('admin/assign_staff.html', flight_id=flight_id,
                           flight=flight, staff_list=get_all_staff())


@admin_bp.route('/add_airline', methods=['GET', 'POST'])
def add_airline_view():
    if request.method == 'POST':
        try:
            name = request.form.get('name', '').strip()
            seats = int(request.form.get('seats') or 180)
            if not name:
                raise ValueError('Airline name is required.')
            airline_id = request.form.get('airline_id', '').strip()
            add_airline(name, seats, int(airline_id) if airline_id.isdigit() else None)
            flash('Airline added successfully!', 'success')
            return redirect(url_for('admin.view_airlines'))
        except Exception as err:
            flash(f'Could not add airline: {err}', 'error')
    return render_template('admin/add_airline.html')


@admin_bp.route('/view_airlines')
def view_airlines():
    return render_template('admin/view_airlines.html', airlines=get_all_airlines())


@admin_bp.route('/add_city', methods=['GET', 'POST'])
def add_city_view():
    if request.method == 'POST':
        try:
            city = request.form.get('city', '').strip()
            if not city:
                raise ValueError('City name is required.')
            add_city(city)
            flash('City added successfully!', 'success')
            return redirect(url_for('admin.view_cities'))
        except Exception as err:
            flash(f'Could not add city: {err}', 'error')
    return render_template('admin/add_city.html')


@admin_bp.route('/view_cities')
def view_cities():
    return render_template('admin/view_cities.html', cities=get_all_cities())


@admin_bp.route('/add_airport', methods=['GET', 'POST'])
def add_airport_view():
    if request.method == 'POST':
        try:
            name = request.form.get('name', '').strip()
            city = request.form.get('city', '').strip()
            code = request.form.get('code', '').strip().upper()
            if not name or not city or not code:
                raise ValueError('Airport name, city and code are required.')
            airport_id = request.form.get('airport_id', '').strip()
            add_airport(name, city, request.form.get('country', 'India').strip() or 'India',
                        code, int(airport_id) if airport_id.isdigit() else None)
            flash('Airport added successfully!', 'success')
            return redirect(url_for('admin.view_airports'))
        except Exception as err:
            flash(f'Could not add airport: {err}', 'error')
    return render_template('admin/add_airport.html', cities=get_all_cities())


@admin_bp.route('/view_airports')
def view_airports():
    return render_template('admin/view_airports.html', airports=get_all_airports())


@admin_bp.route('/bookings')
def bookings():
    return render_template('admin/bookings.html', bookings=get_admin_bookings())


@admin_bp.route('/users')
def users():
    return render_template('admin/users.html', users=get_admin_users())


def _csv_response(filename, header, rows):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows(rows)
    return Response(buf.getvalue(), mimetype='text/csv', headers={
        'Content-Disposition': f'attachment; filename={filename}'})


@admin_bp.route('/export/bookings.csv')
def export_bookings_csv():
    rows = [[b['ticket_id'], b['pnr'], b['passenger_name'] or b['username'],
             b['email'], b['flight_no'], b['airline'],
             f"{b['source']} ({b['source_code']})",
             f"{b['destination']} ({b['dest_code']})",
             b['departure_dt'].strftime('%Y-%m-%d %H:%M') if b['departure_dt'] else '',
             b['seat_no'], b['class'], b['ticket_status'], f"{b['cost']:.2f}"]
            for b in get_admin_bookings()]
    return _csv_response('skybook_bookings.csv',
                         ['Ticket', 'PNR', 'Passenger', 'Email', 'Flight', 'Airline',
                          'From', 'To', 'Departure', 'Seat', 'Class', 'Status', 'Fare INR'],
                         rows)


@admin_bp.route('/export/flights.csv')
def export_flights_csv():
    rows = [[f['flight_id'], f['flight_no'], f['airline'],
             f"{f['source']} ({f['source_code']})",
             f"{f['destination']} ({f['dest_code']})",
             f['departure_dt'].strftime('%Y-%m-%d %H:%M') if f['departure_dt'] else '',
             f['status'], f['capacity'], f['occupied_count'], f['seats_left'],
             f"{f['price']:.2f}"] for f in get_all_flights()]
    return _csv_response('skybook_flights.csv',
                         ['ID', 'Flight', 'Airline', 'From', 'To', 'Departure', 'Status',
                          'Capacity', 'Occupied', 'Seats left', 'Base fare INR'], rows)


def _chart(kind, labels, values, title, fmt=None):
    """Matplotlib chart as base64 PNG; returns None if no data / on error so
    the page still renders with its tables."""
    if not labels or not any(values):
        return None
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        colors = ['#0ea5e9', '#f59e0b', '#10b981', '#ef4444', '#8b5cf6',
                  '#ec4899', '#14b8a6', '#f97316']
        if kind == 'pie':
            fig, ax = plt.subplots(figsize=(5, 4))
            ax.pie(values, labels=labels, autopct='%1.1f%%', startangle=90,
                   colors=colors[:len(values)],
                   textprops={'fontsize': 10},
                   wedgeprops={'linewidth': 2, 'edgecolor': 'white'})
        else:
            fig, ax = plt.subplots(figsize=(6.5, 4))
            bars = ax.barh(labels, values, color=colors[0])
            ax.bar_label(bars, fmt=fmt or '%d', padding=4, fontsize=9)
            ax.invert_yaxis()
            ax.spines[['top', 'right']].set_visible(False)
        ax.set_title(title, fontsize=12, fontweight='bold')
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format='png', bbox_inches='tight', dpi=110)
        plt.close(fig)
        return base64.b64encode(buf.getvalue()).decode('utf-8')
    except Exception:
        return None


@admin_bp.route('/analytics')
def analytics():
    status = get_flight_status_counts()
    routes = get_bookings_per_route()
    tiers = get_loyalty_tier_counts()
    revenue_routes = get_revenue_per_route()
    revenue_airlines = get_revenue_per_airline()
    classes = get_class_booking_counts()
    charts = {
        'flight_status': _chart('pie', [d['status'] for d in status],
                                [d['count'] for d in status], 'Flight Status'),
        'top_routes': _chart('bar', [d['route'] for d in routes],
                             [d['bookings'] for d in routes], 'Bookings by Route'),
        'loyalty_tiers': _chart('pie', [d['tier_level'] for d in tiers],
                                [d['count'] for d in tiers], 'Loyalty Tiers'),
        'revenue': _chart('bar', [d['route'] for d in revenue_routes],
                          [d['revenue'] for d in revenue_routes],
                          'Revenue by Route (₹)', fmt='₹%.0f'),
        'revenue_airline': _chart('bar', [d['airline'] for d in revenue_airlines],
                                  [d['revenue'] for d in revenue_airlines],
                                  'Revenue by Airline (₹)', fmt='₹%.0f'),
        'booking_class': _chart('pie', [d['class'] for d in classes],
                                [d['count'] for d in classes], 'Economy vs Business'),
    }
    return render_template('admin/analytics.html', charts=charts,
                           summary=get_analytics_summary(),
                           revenue_routes=revenue_routes,
                           revenue_airlines=revenue_airlines)


@admin_bp.route('/backup/status')
def backup_status():
    """Admin-only Neon backup status (SQLite stays primary). The
    admin_bp before_request guard requires a signed-in admin."""
    import backup
    return jsonify(backup.backup_status())


@admin_bp.route('/backup/neon', methods=['POST'])
def backup_neon_now():
    """Admin-only manual snapshot of the SQLite DB to Neon backup.
    Never fails the request: backup errors are reported, not raised."""
    import backup
    result = backup.backup_now(reason='admin-manual')
    flash(result['message'], 'success' if result.get('ok') else 'warning')
    return redirect(url_for('admin.admin_dashboard'))
