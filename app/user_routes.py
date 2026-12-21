import io
import re
from functools import wraps

from flask import (Blueprint, flash, redirect, render_template, request,
                   session, url_for)

from app.models import (apply_discount, book_flight, build_seat_map, cancel_booked_flight,
                        check_if_user_has_passenger_profile, check_in,
                        create_reset_code, get_booked_flights, get_flight_by_id,
                        get_loyalty_points, get_ticket_detail, get_user_by_email,
                        get_user_by_id, get_user_profile, register_user,
                        reset_password_with_code, update_user_password,
                        update_user_profile, verify_and_migrate)

user_bp = Blueprint('user', __name__, url_prefix='/user')
EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get('user_id'):
            flash('Please log in first.', 'warning')
            return redirect(url_for('user.login', next=request.path))
        return view(*args, **kwargs)
    return wrapped


def _safe_next(value):
    return value if value and value.startswith('/') and not value.startswith('//') else None


@user_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', password)
        if not username or not EMAIL_RE.match(email):
            flash('Please enter your name and a valid email address.', 'error')
            return render_template('user/register.html', username=username, email=email)
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return render_template('user/register.html', username=username, email=email)
        if password != confirm:
            flash('Passwords do not match.', 'error')
            return render_template('user/register.html', username=username, email=email)
        try:
            register_user(username, email, password)  # ID auto-generated
        except ValueError as err:
            flash(str(err), 'error')
            return render_template('user/register.html', username=username, email=email)
        except Exception:
            flash('Registration failed. Please try again.', 'error')
            return render_template('user/register.html', username=username, email=email)
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('user.login'))
    return render_template('user/register.html', username='', email='')


@user_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        user = get_user_by_email(email)
        if user and verify_and_migrate('Users', 'user_id', user['user_id'],
                                       'password', user['password'], password):
            session['user_id'] = user['user_id']
            session['user_name'] = user['username']
            flash(f"Welcome back, {user['username']}!", 'success')
            return redirect(_safe_next(request.args.get('next'))
                            or _safe_next(request.form.get('next'))
                            or url_for('user.user_dashboard'))
        flash('Invalid email or password.', 'error')
        return render_template('user/login.html', email=email,
                               next=request.args.get('next', ''))
    return render_template('user/login.html', email='', next=request.args.get('next', ''))


@user_bp.route('/logout')
def logout_user():
    session.pop('user_id', None)
    session.pop('user_name', None)
    flash('You have been logged out.', 'success')
    return redirect(url_for('landing_page'))


@user_bp.route('/')
@login_required
def user_dashboard():
    loyalty = get_loyalty_points(session['user_id'])
    flights = get_booked_flights(session['user_id'])
    return render_template('user/dashboard.html', loyalty=loyalty, flights=flights)


@user_bp.route('/user_profile', methods=['GET', 'POST'])
@login_required
def profile():
    user_id = session['user_id']
    if request.method == 'POST':
        try:
            update_user_profile(user_id, request.form.get('f_name', '').strip(),
                                request.form.get('m_name', '').strip(),
                                request.form.get('l_name', '').strip(),
                                request.form.get('dob', '').strip())
            flash('Profile updated successfully.', 'success')
        except Exception:
            flash('Profile could not be updated. Please try again.', 'error')
        return redirect(_safe_next(request.args.get('next')) or url_for('user.profile'))
    return render_template('user/profile.html', user=get_user_profile(user_id),
                           account=get_user_by_id(user_id))


@user_bp.route('/book_flight', methods=['GET'])
@login_required
def book_flight_view():
    """Legacy entry point: send users to real search."""
    return redirect(url_for('search'))


@user_bp.route('/book/<int:flight_id>', methods=['GET', 'POST'])
@login_required
def book(flight_id):
    user_id = session['user_id']
    flight = get_flight_by_id(flight_id)
    if not flight:
        flash('Flight not found.', 'error')
        return redirect(url_for('search'))
    if not check_if_user_has_passenger_profile(user_id):
        flash('Please update your profile before booking a flight.', 'warning')
        return redirect(url_for('user.profile'))
    try:
        passengers = min(9, max(1, int(request.values.get('passengers', 1))))
    except ValueError:
        passengers = 1
    travel_class = request.values.get('class', 'Economy')
    if travel_class not in ('Economy', 'Business'):
        travel_class = 'Economy'
    loyalty = get_loyalty_points(user_id)
    selected = []
    form = {}
    if request.method == 'POST':
        selected = [s for s in request.form.get('seats', '').split(',') if s]
        form = {k: request.form.get(k, '') for k in
                ('passenger_name', 'card_no', 'expire_date', 'apply_discount')}
        if len(selected) != passengers:
            flash(f'Please select exactly {passengers} seat(s) '
                  f'({len(selected)} selected).', 'error')
        else:
            try:
                result = book_flight(
                    user_id, flight_id, selected, request.form.get('card_no', ''),
                    request.form.get('expire_date', ''), request.form.get('cvv', ''),
                    passenger_name=request.form.get('passenger_name', ''),
                    travel_class=travel_class,
                    apply_discount=request.form.get('apply_discount') == '1')
            except ValueError as err:
                # Failed payment/validation: error shown, no ticket created,
                # points unchanged, user stays on the booking page.
                flash(f'Booking failed: {err}', 'error')
            except Exception:
                flash('Booking failed due to a server error. No payment was taken.',
                      'error')
            else:
                msg = (f"Booking confirmed! PNR {result['pnr']} · "
                       f"{len(result['seats'])} seat(s) {', '.join(result['seats'])} · "
                       f"paid ₹{result['total']:,.0f}")
                if result['discount']:
                    msg += f" (loyalty discount ₹{result['discount']:,.0f} applied)"
                msg += f" · +{result['points_earned']} loyalty points."
                flash(msg, 'success')
                return redirect(url_for('user.ticket',
                                        ticket_id=result['ticket_ids'][0]))
        flight = get_flight_by_id(flight_id)  # refresh occupancy
    profile_row = get_user_profile(user_id) or {}
    default_name = ' '.join(p for p in [profile_row.get('f_name'),
                                        profile_row.get('l_name')] if p)
    return render_template(
        'user/book_flight.html', flight=flight, passengers=passengers,
        travel_class=travel_class, loyalty=loyalty, selected=selected, form=form,
        default_name=default_name,
        seat_rows=build_seat_map(flight, travel_class))


def _qr_svg(payload):
    try:
        import qrcode
        import qrcode.image.svg
        img = qrcode.make(payload, image_factory=qrcode.image.svg.SvgPathImage,
                          box_size=10, border=2)
        buf = io.BytesIO()
        img.save(buf)
        svg = buf.getvalue().decode('utf-8')
        return svg[svg.index('<svg'):]
    except Exception:
        return ''


@user_bp.route('/ticket/<int:ticket_id>')
@login_required
def ticket(ticket_id):
    detail = get_ticket_detail(ticket_id, session['user_id'])
    if not detail:
        flash('Booking not found.', 'error')
        return redirect(url_for('user.user_dashboard'))
    payload = (f"SKYBOOK|PNR:{detail.get('pnr')}|FLIGHT:{detail['flight_no']}|"
               f"{detail['source_code']}-{detail['dest_code']}|"
               f"SEAT:{detail['seat_no']}|CLASS:{detail['class']}|"
               f"STATUS:{detail['ticket_status']}")
    return render_template('user/ticket.html', t=detail, qr_svg=_qr_svg(payload),
                           loyalty=get_loyalty_points(session['user_id']))


@user_bp.route('/checkin/<int:ticket_id>', methods=['POST'])
@login_required
def checkin(ticket_id):
    try:
        gate = check_in(session['user_id'], ticket_id)
        flash(f'Checked in successfully! Gate {gate}. '
              'Your boarding pass is ready below.', 'success')
    except ValueError as err:
        flash(str(err), 'error')
    return redirect(url_for('user.ticket', ticket_id=ticket_id))


@user_bp.route('/cancel/<int:ticket_id>', methods=['POST'])
@user_bp.route('/cancel_flight/<int:booking_id>/<int:flight_id>', methods=['POST'])
@login_required
def cancel_flight(ticket_id=None, booking_id=None, flight_id=None):
    ticket_id = ticket_id or booking_id
    try:
        result = cancel_booked_flight(ticket_id, session['user_id'])
        msg = (f"Booking {result['pnr']} cancelled. "
               f"Refund of ₹{result['refund']:,.0f} (90% of fare) will be "
               'credited to your card in 5–7 business days.')
        if result['points_restored']:
            msg += f" {result['points_restored']} redeemed points restored."
        if result['points_reversed']:
            msg += f" {result['points_reversed']} earned points reversed."
        flash(msg, 'success')
    except ValueError as err:
        flash(str(err), 'error')
    return redirect(url_for('user.user_dashboard'))


@user_bp.route('/apply_discount/<int:booking_id>', methods=['POST'])
@login_required
def apply_discount_view(booking_id):
    ok, message = apply_discount(session['user_id'], booking_id)
    flash(message, 'success' if ok else 'error')
    return redirect(url_for('user.user_dashboard'))


@user_bp.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        user = get_user_by_id(session['user_id'])
        current = request.form.get('current_password', '')
        new = request.form.get('new_password', '')
        confirm = request.form.get('confirm_password', '')
        if not user or not verify_and_migrate('Users', 'user_id', user['user_id'],
                                              'password', user['password'], current):
            flash('Current password is incorrect.', 'error')
        elif len(new) < 6:
            flash('New password must be at least 6 characters.', 'error')
        elif new != confirm:
            flash('New passwords do not match.', 'error')
        else:
            update_user_password(session['user_id'], new)
            flash('Password updated successfully.', 'success')
            return redirect(url_for('user.user_dashboard'))
    return render_template('user/change_password.html')


@user_bp.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        step = request.form.get('step', '1')
        email = request.form.get('email', '').strip()
        if step == '1':
            code = create_reset_code(email)
            if not code:
                flash('No account found with that email address.', 'error')
                return render_template('user/forgot_password.html', step=1, email='')
            # Demo mode has no mail server, so the code is shown on screen,
            # clearly labelled. It must still be entered to reset.
            return render_template('user/forgot_password.html', step=2, email=email,
                                   demo_code=code)
        new = request.form.get('new_password', '')
        confirm = request.form.get('confirm_password', '')
        if len(new) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return render_template('user/forgot_password.html', step=2, email=email)
        if new != confirm:
            flash('Passwords do not match.', 'error')
            return render_template('user/forgot_password.html', step=2, email=email)
        ok, message = reset_password_with_code(
            email, request.form.get('code', ''), new)
        if not ok:
            flash(message, 'error')
            return render_template('user/forgot_password.html', step=2, email=email)
        flash(message, 'success')
        return render_template('user/forgot_password.html', step=3, email=email)
    return render_template('user/forgot_password.html', step=1, email='')
