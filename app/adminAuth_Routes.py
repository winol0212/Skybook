from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from app.models import get_admin_by_email, verify_and_migrate

admin_auth_bp = Blueprint('admin_auth', __name__, url_prefix='/admin/auth')


@admin_auth_bp.route('/register', methods=['GET', 'POST'])
def register_admin():
    """Public admin self-registration is disabled: only seeded admins (or an
    already signed-in admin) may reach this page."""
    if not session.get('admin_id'):
        flash('Admin registration is disabled. Please sign in with a seeded '
              'admin account.', 'warning')
        return redirect(url_for('admin_auth.login_admin'))
    flash('New admin accounts are created by the system administrator only.',
          'warning')
    return redirect(url_for('admin.admin_dashboard'))


@admin_auth_bp.route('/login', methods=['GET', 'POST'])
def login_admin():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        admin = get_admin_by_email(email)
        if admin and verify_and_migrate('Admin', 'admin_id', admin['admin_id'],
                                        'admin_pwd', admin['admin_pwd'], password):
            session['admin_id'] = admin['admin_id']
            session['admin_name'] = admin['admin_name']
            flash(f"Welcome, {admin['admin_name']}!", 'success')
            return redirect(url_for('admin.admin_dashboard'))
        flash('Invalid email or password.', 'error')
        return render_template('admin/login.html', email=email)
    return render_template('admin/login.html', email='')


@admin_auth_bp.route('/logout')
def logout_admin():
    session.pop('admin_id', None)
    session.pop('admin_name', None)
    flash('Admin signed out.', 'success')
    return redirect(url_for('admin_auth.login_admin'))
