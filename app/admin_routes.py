from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from app.models import add_flight, get_all_flights, delete_flight, assign_staff_to_flight,get_all_airlines,get_all_cities,get_all_airports;
from config import init_db
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
import io
import base64
from app.models import (
    get_flight_status_counts,
    get_bookings_per_route,
    get_loyalty_tier_counts,
    get_revenue_per_route,
    get_class_booking_counts
)
# Create a Blueprint for Admin with the url prefix '/admin'
admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

# Admin Dashboard: Display all flights
@admin_bp.route('/')
def admin_dashboard():
    admin_id = session.get('admin_id')
    if not admin_id:
        flash("Please log in first.")
        return redirect(url_for('admin_auth.login_admin'))
    source = request.args.get('source')
    destination = request.args.get('destination')

    # Fetch filtered flights or all flights if no filter is applied
    flights = get_all_flights(source, destination)
    return render_template('admin/dashboard.html', flights=flights)


@admin_bp.route('/add_flight', methods=['GET', 'POST'])
def add_flight_view():
    if request.method == 'POST':
        try:
            admin_id = session.get('admin_id')
            if not admin_id:
                flash("Please log in first.")
                return redirect(url_for('admin_auth.login_admin'))
            
            # Collect form data
            flight_data = {
                'flight_id': int(request.form['flight_id']),
                'arrival': request.form['arrival'],
                'departure': request.form['departure'],
                'destination': request.form['destination'],
                'source': request.form['source'],
                'airline': request.form['airline'],
                'seats': int(request.form['seats']),
                'duration': float(request.form['duration']),
                'price': float(request.form['price']),
                'status': request.form['status'],
                'issue': request.form.get('issue', None),  # Optional field
                'last_seat': int(request.form['last_seat']),
                'bus_seats': int(request.form['bus_seats']),
                'last_bus_seat': int(request.form['last_bus_seat']),
                'admin_id': int(request.form['admin_id']),
                'airline_id': int(request.form['airline_id']),
                'city': request.form['city']
            }

            # Call the function to add flight data to the database
            add_flight(flight_data)
            print("Form data received:", flight_data)

            flash("Flight added successfully!", "success")
            return redirect(url_for('admin.admin_dashboard'))
        except Exception as e:
            flash(f"An error occurred: {e}", "danger")
            return redirect(url_for('admin.add_flight_view'))
    
    # Render the add flight form for GET requests
    return render_template('admin/add_flight.html')



@admin_bp.route('/assign_staff/<int:flight_id>', methods=['GET', 'POST'])
def assign_staff_view(flight_id):
    """
    Assign staff to a flight based on the flight_id.
    """
    if request.method == 'POST':
        staff_id = int(request.form['staff_id'])
        admin_id = session.get('admin_id')
        if not admin_id:
            flash("Please log in first.")
            return redirect(url_for('admin_auth.login_admin'))
        try:
            assign_staff_to_flight(staff_id, flight_id)
            flash(f"Staff with ID {staff_id} assigned to Flight {flight_id} successfully!", "success")
            return redirect(url_for('admin.admin_dashboard'))
        except Exception as e:
            flash(f"An error occurred while assigning staff: {e}", "danger")
            return redirect(url_for('admin.assign_staff_view', flight_id=flight_id))

    # Fetch all staff for the dropdown
    staff_list = get_all_staff()
    return render_template('admin/assign_staff.html', flight_id=flight_id, staff_list=staff_list)


# Delete Flight: Allows the admin to delete a flight
@admin_bp.route('/delete_flight/<int:flight_id>', methods=['POST'])
def delete_flight_view(flight_id):
    """
    Deletes a flight from the database based on the given flight_id.
    """
    try:
        admin_id = session.get('admin_id')
        if not admin_id:
            flash("Please log in first.")
            return redirect(url_for('admin_auth.login_admin'))
        delete_flight(flight_id)
        flash(f"Flight with ID {flight_id} deleted successfully!", "success")
    except Exception as e:
        flash(f"An error occurred while deleting the flight: {e}", "danger")
    return redirect(url_for('admin.admin_dashboard'))


def get_all_staff():
    """
    Fetches all staff from the Staff table.
    """
    connection = init_db()
    cursor = connection.cursor(dictionary=True)

    try:
        query = "SELECT * FROM Staff"
        cursor.execute(query)
        staff = cursor.fetchall()
        return staff
    finally:
        cursor.close()
        connection.close() 
        

@admin_bp.route('/add_airline', methods=['GET', 'POST'])
def add_airline_view():
    """
    Allows the admin to add a new airline.
    """
    if request.method == 'POST':
        try:
            admin_id = session.get('admin_id')
            if not admin_id:
                flash("Please log in first.")
                return redirect(url_for('admin_auth.login_admin'))

            # Collect form data
            airline_id = request.form['airline_id']
            airline_name = request.form['name']
            seats = request.form['seats']

            # Add airline to the database
            connection = init_db()
            cursor = connection.cursor()
            query = "INSERT INTO Airline (airline_id, name, seats) VALUES (%s, %s, %s)"
            cursor.execute(query, (airline_id, airline_name, seats))
            connection.commit()

            flash("Airline added successfully!", "success")
            return redirect(url_for('admin.admin_dashboard'))
        except Exception as e:
            flash(f"An error occurred while adding the airline: {e}", "danger")
        finally:
            cursor.close()
            connection.close()

    return render_template('admin/add_airline.html')

@admin_bp.route('/add_city', methods=['GET', 'POST'])
def add_city_view():
    """
    Allows the admin to add a new city.
    """
    if request.method == 'POST':
        try:
            admin_id = session.get('admin_id')
            if not admin_id:
                flash("Please log in first.", "warning")
                return redirect(url_for('admin_auth.login_admin'))

            # Collect form data
            city_name = request.form['city']

            # Add city to the database
            connection = init_db()
            cursor = connection.cursor()
            query = "INSERT INTO Cities (city) VALUES (%s)"
            cursor.execute(query, (city_name,))
            connection.commit()

            flash("City added successfully!", "success")
            return redirect(url_for('admin.admin_dashboard'))  # Redirect to the dashboard
        except Exception as e:
            flash(f"An error occurred while adding the city: {e}", "danger")
        finally:
            cursor.close()
            connection.close()

    return render_template('admin/add_city.html')

@admin_bp.route('/add_airport', methods=['GET', 'POST'])

def add_airport_view():
    """
    Allows the admin to add a new airport.
    """
    connection = init_db()
    cursor = connection.cursor(dictionary=True)
    try:
        # Fetch all cities for the dropdown
        cursor.execute("SELECT city FROM Cities")
        cities = cursor.fetchall()
    except Exception as e:
        flash(f"Error fetching cities: {e}", "danger")
        cities = []
    finally:
        cursor.close()
        connection.close()

    if request.method == 'POST':
        try:
            admin_id = session.get('admin_id')
            if not admin_id:
                flash("Please log in first.")
                return redirect(url_for('admin_auth.login_admin'))

            # Collect form data
            airport_id = request.form['airport_id']
            airport_name = request.form['name']
            city = request.form['city']
            country = request.form['country']
            code = request.form['code']

            # Add airport to the database
            connection = init_db()
            cursor = connection.cursor()
            query = """
                INSERT INTO Airport (airport_id, name, city, country, code) 
                VALUES (%s, %s, %s, %s, %s)
            """
            cursor.execute(query, (airport_id, airport_name, city, country, code))
            connection.commit()

            flash("Airport added successfully!", "success")
            return redirect(url_for('admin.admin_dashboard'))
        except Exception as e:
            flash(f"An error occurred while adding the airport: {e}", "danger")
        finally:
            cursor.close()
            connection.close()

    return render_template('admin/add_airport.html', cities=cities)

@admin_bp.route('/view_airports')
def view_airports():
    """
    Displays all airports.
    """
    try:
        airports = get_all_airports()
        return render_template('admin/view_airports.html', airports=airports)
    except Exception as e:
        flash(f"Error retrieving airports: {e}", "danger")
        return redirect(url_for('admin.admin_dashboard'))
    
@admin_bp.route('/view_cities')
def view_cities():
    """
    Displays all cities.
    """
    try:
        cities = get_all_cities()
        return render_template('admin/view_cities.html', cities=cities)
    except Exception as e:
        flash(f"Error retrieving cities: {e}", "danger")
        return redirect(url_for('admin.admin_dashboard'))
    

    
@admin_bp.route('/view_airlines')
def view_airlines():
    """
    Displays all airlines.
    """
    try:
        airlines = get_all_airlines()
        return render_template('admin/view_airlines.html', airlines=airlines)
    except Exception as e:
        flash(f"Error retrieving airlines: {e}", "danger")
        return redirect(url_for('admin.admin_dashboard'))


def make_chart(fig):
    """Convert matplotlib figure to base64 string for HTML embedding"""
    buf = io.BytesIO()
    fig.savefig(buf, format='png', bbox_inches='tight',
                facecolor='#111827', edgecolor='none', dpi=120)
    buf.seek(0)
    img_base64 = base64.b64encode(buf.read()).decode('utf-8')
    plt.close(fig)
    return img_base64


@admin_bp.route('/analytics')
def analytics():
    charts = {}

    # ── Chart 1: Flight Status Pie Chart ──
    data = get_flight_status_counts()
    if data:
        labels = [d['status'] for d in data]
        sizes  = [d['count']  for d in data]
        colors = ['#0ea5e9','#f59e0b','#10b981','#ef4444','#8b5cf6']
        fig, ax = plt.subplots(figsize=(5, 4), facecolor='#111827')
        wedges, texts, autotexts = ax.pie(
            sizes, labels=labels, autopct='%1.1f%%',
            colors=colors[:len(sizes)], startangle=140,
            textprops={'color': '#f0f4ff', 'fontsize': 11},
            wedgeprops={'linewidth': 2, 'edgecolor': '#111827'}
        )
        for at in autotexts:
            at.set_color('#ffffff')
            at.set_fontsize(10)
        ax.set_title('Flight Status Distribution', color='#f0f4ff',
                     fontsize=13, fontweight='bold', pad=16)
        charts['flight_status'] = make_chart(fig)

    # ── Chart 2: Top Routes Bar Chart ──
    data = get_bookings_per_route()
    if data:
        routes   = [d['route']    for d in data]
        bookings = [d['bookings'] for d in data]
        fig, ax = plt.subplots(figsize=(6, 4), facecolor='#111827')
        ax.set_facecolor('#1a2236')
        bars = ax.barh(routes, bookings, color='#0ea5e9',
                       edgecolor='#0284c7', linewidth=0.8)
        ax.bar_label(bars, fmt='%d', padding=4,
                     color='#38bdf8', fontsize=10)
        ax.set_xlabel('Number of Bookings', color='#94a3b8', fontsize=10)
        ax.set_title('Top 5 Most Booked Routes', color='#f0f4ff',
                     fontsize=13, fontweight='bold', pad=12)
        ax.tick_params(colors='#94a3b8')
        ax.spines[:].set_color('#1e293b')
        for spine in ax.spines.values():
            spine.set_color('#1e293b')
        fig.tight_layout()
        charts['top_routes'] = make_chart(fig)

    # ── Chart 3: Loyalty Tier Pie Chart ──
    data = get_loyalty_tier_counts()
    if data:
        labels = [d['tier_level'] for d in data]
        sizes  = [d['count']      for d in data]
        colors = ['#f59e0b','#94a3b8','#fbbf24','#0ea5e9']
        fig, ax = plt.subplots(figsize=(5, 4), facecolor='#111827')
        wedges, texts, autotexts = ax.pie(
            sizes, labels=labels, autopct='%1.1f%%',
            colors=colors[:len(sizes)], startangle=90,
            textprops={'color': '#f0f4ff', 'fontsize': 11},
            wedgeprops={'linewidth': 2, 'edgecolor': '#111827'}
        )
        for at in autotexts:
            at.set_color('#ffffff')
            at.set_fontsize(10)
        ax.set_title('Loyalty Tier Distribution', color='#f0f4ff',
                     fontsize=13, fontweight='bold', pad=16)
        charts['loyalty_tiers'] = make_chart(fig)

    # ── Chart 4: Revenue per Route Bar Chart ──
    data = get_revenue_per_route()
    if data:
        routes  = [d['route']   for d in data]
        revenue = [d['revenue'] for d in data]
        fig, ax = plt.subplots(figsize=(6, 4), facecolor='#111827')
        ax.set_facecolor('#1a2236')
        bars = ax.barh(routes, revenue, color='#f59e0b',
                       edgecolor='#d97706', linewidth=0.8)
        ax.bar_label(bars, fmt='₹%.0f', padding=4,
                     color='#fbbf24', fontsize=10)
        ax.set_xlabel('Total Revenue (₹)', color='#94a3b8', fontsize=10)
        ax.set_title('Revenue by Route', color='#f0f4ff',
                     fontsize=13, fontweight='bold', pad=12)
        ax.tick_params(colors='#94a3b8')
        for spine in ax.spines.values():
            spine.set_color('#1e293b')
        fig.tight_layout()
        charts['revenue'] = make_chart(fig)

    # ── Chart 5: Economy vs Business Pie Chart ──
    data = get_class_booking_counts()
    if data:
        labels = [d['class']  for d in data]
        sizes  = [d['count']  for d in data]
        colors = ['#0ea5e9','#f59e0b']
        fig, ax = plt.subplots(figsize=(5, 4), facecolor='#111827')
        wedges, texts, autotexts = ax.pie(
            sizes, labels=labels, autopct='%1.1f%%',
            colors=colors[:len(sizes)], startangle=90,
            textprops={'color': '#f0f4ff', 'fontsize': 11},
            wedgeprops={'linewidth': 2, 'edgecolor': '#111827'}
        )
        for at in autotexts:
            at.set_color('#ffffff')
            at.set_fontsize(10)
        ax.set_title('Economy vs Business Bookings', color='#f0f4ff',
                     fontsize=13, fontweight='bold', pad=16)
        charts['booking_class'] = make_chart(fig)

    return render_template('admin/analytics.html', charts=charts)

        
        