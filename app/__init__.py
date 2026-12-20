import os
from flask import Flask, render_template
from app.admin_routes import admin_bp  # Importing admin routes
from app.user_routes import user_bp    # Importing user routes
from app.adminAuth_Routes import admin_auth_bp

app = Flask(__name__)


app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-only-change-me')
app.config['PERMANENT_SESSION_LIFETIME'] = 3600  

# Register blueprints for admin and user routes
app.register_blueprint(admin_bp)
app.register_blueprint(user_bp)
app.register_blueprint(admin_auth_bp)


@app.route('/')
def landing_page():
    return render_template('landing_page.html')

if __name__ == '__main__':
    app.run(debug=True)
