import os
from datetime import timedelta

from flask import Flask, render_template, request

from app.admin_routes import admin_bp
from app.adminAuth_Routes import admin_auth_bp
from app.models import get_airline_names, get_cities, search_flights
from app.user_routes import user_bp
from config import today_ist

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-only-change-me')
app.config['PERMANENT_SESSION_LIFETIME'] = 3600

app.register_blueprint(admin_bp)
app.register_blueprint(user_bp)
app.register_blueprint(admin_auth_bp)

HERO_IMAGE = ('https://images.unsplash.com/photo-1436491865332-7a61a109cc05'
              '?w=1600&q=80&auto=format&fit=crop')


@app.template_filter('inr')
def inr(value):
    try:
        return f"₹{float(value):,.0f}"
    except (TypeError, ValueError):
        return '—'


@app.template_filter('datefmt')
def datefmt(value):
    return value.strftime('%a, %d %b %Y') if value else '—'


@app.template_filter('timefmt')
def timefmt(value):
    return value.strftime('%H:%M') if value else '—'


@app.template_filter('durationfmt')
def durationfmt(hours):
    try:
        minutes = int(round(float(hours) * 60))
    except (TypeError, ValueError):
        return '—'
    return f"{minutes // 60}h {minutes % 60:02d}m"


@app.route('/')
def landing_page():
    popular = search_flights(sort='price')[:6]
    return render_template(
        'landing_page.html', cities=get_cities(), popular=popular,
        hero_image=HERO_IMAGE, today=today_ist().isoformat(),
        default_date=(today_ist() + timedelta(days=1)).isoformat())


@app.route('/search')
def search():
    args = request.args
    try:
        passengers = min(9, max(1, int(args.get('passengers', 1))))
    except ValueError:
        passengers = 1
    travel_class = args.get('class', 'Economy')
    if travel_class not in ('Economy', 'Business'):
        travel_class = 'Economy'
    max_price = args.get('max_price') or None
    try:
        max_price = float(max_price) if max_price else None
    except ValueError:
        max_price = None
    criteria = {
        'source': args.get('from', ''), 'destination': args.get('to', ''),
        'date': args.get('date', ''), 'passengers': passengers,
        'class': travel_class, 'sort': args.get('sort', 'price'),
        'airline': args.get('airline', ''),
        'non_stop': args.get('non_stop') == '1', 'max_price': max_price,
    }
    flights = search_flights(
        source=criteria['source'], destination=criteria['destination'],
        travel_date=criteria['date'], passengers=passengers,
        travel_class=travel_class, sort=criteria['sort'],
        airline=criteria['airline'], non_stop=criteria['non_stop'],
        max_price=max_price)
    return render_template('search.html', flights=flights, criteria=criteria,
                           cities=get_cities(), airlines=get_airline_names(),
                           today=today_ist().isoformat())


@app.errorhandler(404)
def not_found(_error):
    return render_template('index.html'), 404


if __name__ == '__main__':
    app.run(debug=True)
