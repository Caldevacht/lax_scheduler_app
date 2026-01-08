"""
LaX Fabricating Scheduler - Main Application
Phase 6: Notifications & Alerts
"""
import os
import json
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, g
from werkzeug.utils import secure_filename
from config import (Config, WORKCENTERS, WORKCENTERS_BY_LOCATION, LOCATIONS, ROLES, 
                    HOLD_REASONS, FILE_CATEGORIES, FILE_CATEGORY_FOLDERS, PHOTO_STAGES, PRIORITY_LEVELS, 
                    BLUEPRINT_STATUSES, HOLD_CAPABLE_WORKCENTERS, SHOP_FLOOR_WORKCENTERS,
                    OFFICE_WORKCENTERS, CUTTING_WORKCENTERS, DRILLING_WORKCENTERS,
                    PROGRAMMING_DEPENDENT_WORKCENTERS,
                    PO_ITEM_CATEGORIES, PO_UNITS, PO_STATUSES, PO_LINE_STATUSES, 
                    NOTIFICATION_TYPES, EMAIL_CONFIG, BID_STATUSES, FABRICATION_SUB_STATUSES,
                    DEFAULT_PRIORITY, MINNESOTA_WORKCENTERS, WISCONSIN_WORKCENTERS,
                    TRUCK_TYPES, CARRIER_ENTITY_TYPES, TIME_WINDOWS, TRUCK_STATUSES,
                    STOP_LOCATION_TYPES, STOP_ACTIONS, STOP_STATUSES, TRUCK_FILE_PURPOSES,
                    FILE_PURPOSE_ROUTING)
from models import init_db, get_db, User, Job, Note, ScheduledTruck, FileStorage, log_audit, now_iso

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = Config.SECRET_KEY

# Ensure directories exist
os.makedirs('data', exist_ok=True)
os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)


# ============== Authentication Helpers ==============

def login_required(f):
    """Decorator to require login"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def role_required(min_role):
    """Decorator to require minimum role level"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in to access this page.', 'warning')
                return redirect(url_for('login'))
            
            user = User.get_by_id(session['user_id'])
            if not user:
                session.clear()
                return redirect(url_for('login'))
            
            user_level = User.get_role_level(user['role'])
            required_level = User.get_role_level(min_role)
            
            if user_level < required_level:
                flash('You do not have permission to access this page.', 'danger')
                return redirect(url_for('home'))
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


@app.before_request
def load_user():
    """Load current user into g object"""
    g.user = None
    if 'user_id' in session:
        g.user = User.get_by_id(session['user_id'])


@app.context_processor
def inject_globals():
    """Inject global variables into all templates"""
    notif_count = 0
    if g.user:
        notif_count = get_unread_notification_count(g.user['id'])
    
    return {
        'workcenters': WORKCENTERS,
        'workcenters_by_location': WORKCENTERS_BY_LOCATION,
        'minnesota_workcenters': MINNESOTA_WORKCENTERS,
        'wisconsin_workcenters': WISCONSIN_WORKCENTERS,
        'locations': LOCATIONS,
        'hold_reasons': HOLD_REASONS,
        'file_categories': FILE_CATEGORIES,
        'photo_stages': PHOTO_STAGES,
        'priority_levels': PRIORITY_LEVELS,
        'default_priority': DEFAULT_PRIORITY,
        'blueprint_statuses': BLUEPRINT_STATUSES,
        'bid_statuses': BID_STATUSES,
        'fabrication_sub_statuses': FABRICATION_SUB_STATUSES,
        'hold_capable_workcenters': HOLD_CAPABLE_WORKCENTERS,
        'shop_floor_workcenters': SHOP_FLOOR_WORKCENTERS,
        'office_workcenters': OFFICE_WORKCENTERS,
        'cutting_workcenters': CUTTING_WORKCENTERS,
        'drilling_workcenters': DRILLING_WORKCENTERS,
        'po_item_categories': PO_ITEM_CATEGORIES,
        'po_units': PO_UNITS,
        'po_statuses': PO_STATUSES,
        'po_line_statuses': PO_LINE_STATUSES,
        'notification_types': NOTIFICATION_TYPES,
        'truck_types': TRUCK_TYPES,
        'carrier_entity_types': CARRIER_ENTITY_TYPES,
        'time_windows': TIME_WINDOWS,
        'truck_statuses': TRUCK_STATUSES,
        'stop_location_types': STOP_LOCATION_TYPES,
        'stop_actions': STOP_ACTIONS,
        'stop_statuses': STOP_STATUSES,
        'truck_file_purposes': TRUCK_FILE_PURPOSES,
        'unread_notifications': notif_count,
        'current_user': g.user
    }


def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS


def get_file_category_name(code):
    """Get display name for file category code"""
    for c, name in FILE_CATEGORIES:
        if c == code:
            return name
    return code


def get_priority_info(level):
    """Get priority name and description for a level"""
    for lvl, name, desc in PRIORITY_LEVELS:
        if lvl == level:
            return {'level': lvl, 'name': name, 'description': desc}
    return {'level': 2, 'name': 'Standard', 'description': 'Normal flow'}


def get_blueprint_status_name(code):
    """Get display name for blueprint status code"""
    for c, name in BLUEPRINT_STATUSES:
        if c == code:
            return name
    return code


def is_programming_complete(job_id):
    """Check if Programming workcenter is complete for a job"""
    conn = get_db()
    result = conn.execute('''
        SELECT status FROM job_workcenters 
        WHERE job_id = ? AND workcenter_name = 'Programming'
    ''', (job_id,)).fetchone()
    conn.close()
    return result and result['status'] == 2


def can_workcenter_proceed(job_id, workcenter_name):
    """Check if a workcenter can proceed based on dependencies and holds"""
    conn = get_db()
    
    # Check for job-level hold
    job = conn.execute('SELECT hold_status, blueprint_status FROM jobs WHERE id = ?', (job_id,)).fetchone()
    if job['hold_status']:
        conn.close()
        return False, "Job is on hold"
    
    # Check for blueprint approval if this is a fabrication workcenter
    if workcenter_name in PROGRAMMING_DEPENDENT_WORKCENTERS:
        if job['blueprint_status'] != 'approved':
            conn.close()
            return False, "Blueprints not yet approved"
        
        # Check if Programming is complete
        prog = conn.execute('''
            SELECT status FROM job_workcenters 
            WHERE job_id = ? AND workcenter_name = 'Programming'
        ''', (job_id,)).fetchone()
        if not prog or prog['status'] != 2:
            conn.close()
            return False, "Programming not complete"
    
    # Check for workcenter-level hold on any hold-capable workcenter
    holds = conn.execute('''
        SELECT workcenter_name, hold_reason FROM job_workcenters 
        WHERE job_id = ? AND hold_status = 1 AND workcenter_name IN ({})
    '''.format(','.join('?' * len(HOLD_CAPABLE_WORKCENTERS))), 
    [job_id] + list(HOLD_CAPABLE_WORKCENTERS)).fetchall()
    
    conn.close()
    
    if holds:
        hold_names = [h['workcenter_name'] for h in holds]
        return False, f"Blocked by hold on: {', '.join(hold_names)}"
    
    return True, None


# ============== Notification Helpers ==============

def create_notification(user_id, notif_type, title, message, link=None, job_id=None):
    """Create an in-app notification for a user"""
    conn = get_db()
    conn.execute('''
        INSERT INTO notifications (user_id, type, title, message, link, job_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (user_id, notif_type, title, message, link, job_id, now_iso()))
    conn.commit()


def create_notification_for_role(role, notif_type, title, message, link=None, job_id=None, exclude_user_id=None):
    """Create notifications for all users with a specific role"""
    conn = get_db()
    users = conn.execute('SELECT id FROM users WHERE role = ?', (role,)).fetchall()
    for user in users:
        if exclude_user_id and user['id'] == exclude_user_id:
            continue
        conn.execute('''
            INSERT INTO notifications (user_id, type, title, message, link, job_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user['id'], notif_type, title, message, link, job_id, now_iso()))
    conn.commit()


def create_notification_for_roles(roles, notif_type, title, message, link=None, job_id=None, exclude_user_id=None):
    """Create notifications for all users with any of the specified roles"""
    conn = get_db()
    placeholders = ','.join('?' * len(roles))
    users = conn.execute(f'SELECT id FROM users WHERE role IN ({placeholders})', roles).fetchall()
    for user in users:
        if exclude_user_id and user['id'] == exclude_user_id:
            continue
        conn.execute('''
            INSERT INTO notifications (user_id, type, title, message, link, job_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user['id'], notif_type, title, message, link, job_id, now_iso()))
    conn.commit()


def get_user_notification_prefs(user_id):
    """Get notification preferences for a user, creating defaults if needed"""
    conn = get_db()
    prefs = conn.execute('SELECT * FROM notification_preferences WHERE user_id = ?', (user_id,)).fetchone()
    if not prefs:
        conn.execute('INSERT INTO notification_preferences (user_id) VALUES (?)', (user_id,))
        conn.commit()
        prefs = conn.execute('SELECT * FROM notification_preferences WHERE user_id = ?', (user_id,)).fetchone()
    return prefs


def send_email_notification(to_email, subject, body_text, body_html=None):
    """Send an email notification"""
    if not EMAIL_CONFIG.get('ENABLED') or not EMAIL_CONFIG.get('SMTP_USER'):
        return False
    
    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f"[LaX Scheduler] {subject}"
        msg['From'] = f"{EMAIL_CONFIG['FROM_NAME']} <{EMAIL_CONFIG['SMTP_USER']}>"
        msg['To'] = to_email
        
        msg.attach(MIMEText(body_text, 'plain'))
        if body_html:
            msg.attach(MIMEText(body_html, 'html'))
        
        with smtplib.SMTP(EMAIL_CONFIG['SMTP_SERVER'], EMAIL_CONFIG['SMTP_PORT']) as server:
            server.starttls()
            server.login(EMAIL_CONFIG['SMTP_USER'], EMAIL_CONFIG['SMTP_PASS'])
            server.sendmail(EMAIL_CONFIG['SMTP_USER'], to_email, msg.as_string())
        
        return True
    except Exception as e:
        print(f"Email error: {e}")
        return False


def notify_job_event(job_id, event_type, message, triggered_by_user_id=None):
    """Send notifications for a job event to relevant users"""
    conn = get_db()
    job = conn.execute('SELECT number, addendum, description FROM jobs WHERE id = ?', (job_id,)).fetchone()
    if not job:
        return
    
    job_label = f"#{job['number']}{job['addendum']}"
    title = f"Job {job_label}: {event_type}"
    link = url_for('job_detail', job_id=job_id)
    
    # Map event types to notification preferences
    pref_map = {
        'hold_placed': 'email_hold_placed',
        'hold_released': 'email_hold_released', 
        'job_completed': 'email_job_completed',
    }
    
    # Notify foremen and managers
    roles_to_notify = ['admin', 'foreman', 'manager']
    users = conn.execute(f'''
        SELECT u.id, u.email FROM users u
        WHERE u.role IN ({','.join('?' * len(roles_to_notify))})
    ''', roles_to_notify).fetchall()
    
    for user in users:
        if triggered_by_user_id and user['id'] == triggered_by_user_id:
            continue
        
        # Create in-app notification
        conn.execute('''
            INSERT INTO notifications (user_id, type, title, message, link, job_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user['id'], event_type, title, message, link, job_id, now_iso()))
        
        # Check email preferences and send if enabled
        prefs = get_user_notification_prefs(user['id'])
        pref_field = pref_map.get(event_type)
        if prefs['email_enabled'] and pref_field and prefs[pref_field] and user['email']:
            send_email_notification(user['email'], title, f"{message}\n\nView job: {request.host_url}{link}")
    
    conn.commit()


def get_unread_notification_count(user_id):
    """Get count of unread notifications for a user"""
    conn = get_db()
    count = conn.execute(
        'SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0', 
        (user_id,)
    ).fetchone()[0]
    return count


# ============== Authentication Routes ==============

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        user = User.get_by_username(username)
        
        if user and User.verify_password(user, password):
            session['user_id'] = user['id']
            session['user_name'] = f"{user['first_name']} {user['last_name']}"
            session['user_role'] = user['role']
            User.update_last_login(user['id'])
            
            flash(f'Welcome, {user["first_name"]}!', 'success')
            
            # Redirect based on role
            if user['role'] == 'worker':
                assigned = User.get_assigned_workcenters(user['id'])
                if len(assigned) == 1:
                    return redirect(url_for('station', workcenter=assigned[0].replace(' ', '_').replace('/', '-')))
            return redirect(url_for('home'))
        else:
            flash('Invalid username or password.', 'danger')
    
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


# ============== Main Routes ==============

@app.route('/')
@login_required
def home():
    # Get summary stats
    conn = get_db()
    
    total_active = conn.execute('SELECT COUNT(*) FROM jobs WHERE archived = 0 AND hold_status = 0 AND is_draft = 0').fetchone()[0]
    total_held = conn.execute('SELECT COUNT(*) FROM jobs WHERE archived = 0 AND hold_status = 1').fetchone()[0]
    hot_jobs = conn.execute('SELECT COUNT(*) FROM jobs WHERE archived = 0 AND priority >= 9 AND hold_status = 0 AND is_draft = 0').fetchone()[0]
    rush_jobs = conn.execute('SELECT COUNT(*) FROM jobs WHERE archived = 0 AND priority >= 7 AND hold_status = 0 AND is_draft = 0').fetchone()[0]
    draft_jobs = conn.execute('SELECT COUNT(*) FROM jobs WHERE is_draft = 1').fetchone()[0]
    
    # Jobs shipping this week
    from datetime import datetime, timedelta
    today = datetime.now().strftime('%Y-%m-%d')
    week_end = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
    shipping_soon = conn.execute('''
        SELECT COUNT(*) FROM jobs WHERE archived = 0 AND hold_status = 0 AND is_draft = 0
        AND current_ship_date BETWEEN ? AND ?
    ''', (today, week_end)).fetchone()[0]
    
    # Get draft jobs for foreman review
    drafts = []
    if g.user['role'] in ('admin', 'foreman'):
        drafts = conn.execute('''
            SELECT * FROM jobs WHERE is_draft = 1 ORDER BY created_at DESC
        ''').fetchall()
    
    conn.close()
    
    return render_template('home.html', 
                          total_active=total_active,
                          total_held=total_held,
                          hot_jobs=hot_jobs,
                          rush_jobs=rush_jobs,
                          draft_jobs=draft_jobs,
                          shipping_soon=shipping_soon,
                          drafts=drafts)


# ============== Job Routes ==============

@app.route('/jobs')
@login_required
def job_list():
    location_filter = request.args.get('location', 'All')
    show_held = request.args.get('show_held', '0') == '1'
    
    active_jobs = Job.get_active_jobs(location_filter)
    held_jobs = Job.get_held_jobs(location_filter) if show_held else []
    
    return render_template('job_list.html', 
                          active_jobs=active_jobs, 
                          held_jobs=held_jobs,
                          location_filter=location_filter,
                          show_held=show_held)


@app.route('/job/new', methods=['GET', 'POST'])
@role_required('management')
def job_new():
    # Check if management user creating draft
    is_draft = g.user['role'] == 'management'
    
    if request.method == 'POST':
        data = {
            'number': request.form.get('number', '').strip(),
            'addendum': request.form.get('addendum', '').strip(),
            'description': request.form.get('description', '').strip(),
            'customer_name': request.form.get('customer_name', '').strip(),
            'customer_po': request.form.get('customer_po', '').strip(),
            'internal_po': request.form.get('internal_po', '').strip(),
            'location': request.form.get('location', 'SG'),
            'ship_date': request.form.get('ship_date', ''),
            'priority': int(request.form.get('priority', 2)),
            'blueprint_status': request.form.get('blueprint_status', 'bid'),
            'is_draft': 1 if request.form.get('is_draft') else 0
        }
        
        if not data['number']:
            flash('Job number is required.', 'danger')
            return render_template('job_form.html', job=None, edit_mode=False, is_draft=is_draft)
        
        job_id = Job.create(data, session['user_name'])
        
        if job_id:
            # Assign workcenters (only if not draft)
            if not data['is_draft']:
                selected_workcenters = request.form.getlist('workcenters')
                if selected_workcenters:
                    Job.set_workcenters(job_id, selected_workcenters, PROGRAMMING_DEPENDENT_WORKCENTERS)
            
            if data['is_draft']:
                log_audit(job_id, 'Draft Created', f"Draft job #{data['number']}{data['addendum']} submitted for review", 
                         session['user_id'], session['user_name'])
                flash(f"Draft job #{data['number']}{data['addendum']} submitted for foreman review.", 'success')
                return redirect(url_for('home'))
            else:
                log_audit(job_id, 'Job Created', f"Job #{data['number']}{data['addendum']} created", 
                         session['user_id'], session['user_name'])
                flash(f"Job #{data['number']}{data['addendum']} created successfully.", 'success')
                return redirect(url_for('job_detail', job_id=job_id))
        else:
            flash('Job number + addendum already exists.', 'danger')
    
    return render_template('job_form.html', job=None, edit_mode=False, is_draft=is_draft)


@app.route('/job/<int:job_id>')
@login_required
def job_detail(job_id):
    job = Job.get_by_id(job_id)
    if not job:
        flash('Job not found.', 'danger')
        return redirect(url_for('home'))
    
    job_workcenters = Job.get_workcenters(job_id)
    notes = Note.get_for_job(job_id)
    
    # Get all workcenter statuses as dict
    wc_status = {wc['workcenter_name']: wc for wc in job_workcenters}
    
    # Get files for this job
    conn = get_db()
    files_raw = conn.execute('''
        SELECT * FROM file_attachments WHERE job_id = ? ORDER BY uploaded_at DESC
    ''', (job_id,)).fetchall()
    
    # Get trucks associated with this job
    job_trucks = conn.execute('''
        SELECT st.*, c.name as carrier_name,
               tj.pickup_stop_id, tj.dropoff_stop_id
        FROM scheduled_trucks st
        JOIN truck_jobs tj ON st.id = tj.truck_id
        LEFT JOIN carriers c ON st.carrier_id = c.id
        WHERE tj.job_id = ?
        ORDER BY st.scheduled_date DESC
    ''', (job_id,)).fetchall()
    
    conn.close()
    
    # Add category names
    files = []
    for f in files_raw:
        f_dict = dict(f)
        f_dict['category_name'] = get_file_category_name(f['category'])
        files.append(f_dict)
    
    return render_template('job_detail.html', job=job, job_workcenters=job_workcenters, 
                          wc_status=wc_status, notes=notes, files=files, job_trucks=job_trucks)


@app.route('/job/<int:job_id>/edit', methods=['GET', 'POST'])
@role_required('foreman')
def job_edit(job_id):
    job = Job.get_by_id(job_id)
    if not job:
        flash('Job not found.', 'danger')
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        conn = get_db()
        conn.execute('''
            UPDATE jobs SET number = ?, addendum = ?, description = ?, customer_name = ?,
            customer_po = ?, internal_po = ?, location = ?, current_ship_date = ?, priority = ?
            WHERE id = ?
        ''', (
            request.form.get('number', '').strip(),
            request.form.get('addendum', '').strip(),
            request.form.get('description', '').strip(),
            request.form.get('customer_name', '').strip(),
            request.form.get('customer_po', '').strip(),
            request.form.get('internal_po', '').strip(),
            request.form.get('location', 'SG'),
            request.form.get('ship_date', ''),
            1 if request.form.get('priority') == '1' else 0,
            job_id
        ))
        conn.commit()
        conn.close()
        
        # Update workcenters
        selected_workcenters = request.form.getlist('workcenters')
        Job.set_workcenters(job_id, selected_workcenters)
        
        log_audit(job_id, 'Job Updated', 'Job details modified', session['user_id'], session['user_name'])
        flash('Job updated successfully.', 'success')
        return redirect(url_for('job_detail', job_id=job_id))
    
    # Get currently assigned workcenters
    current_wcs = [wc['workcenter_name'] for wc in Job.get_workcenters(job_id)]
    
    return render_template('job_form.html', job=job, edit_mode=True, current_workcenters=current_wcs)


@app.route('/job/<int:job_id>/hold', methods=['POST'])
@role_required('foreman')
def job_hold(job_id):
    reason = request.form.get('hold_reason', '')
    custom_reason = request.form.get('hold_reason_custom', '')
    
    Job.set_hold(job_id, reason, custom_reason, session['user_name'])
    log_audit(job_id, 'Job Hold', f'Put on hold: {reason} {custom_reason}', session['user_id'], session['user_name'])
    flash('Job placed on hold.', 'warning')
    return redirect(url_for('job_detail', job_id=job_id))


@app.route('/job/<int:job_id>/release-hold', methods=['POST'])
@role_required('foreman')
def job_release_hold(job_id):
    Job.release_hold(job_id)
    log_audit(job_id, 'Hold Released', 'Job hold released', session['user_id'], session['user_name'])
    flash('Job hold released.', 'success')
    return redirect(url_for('job_detail', job_id=job_id))


@app.route('/job/<int:job_id>/archive', methods=['POST'])
@role_required('foreman')
def job_archive(job_id):
    conn = get_db()
    conn.execute('UPDATE jobs SET archived = 1 WHERE id = ?', (job_id,))
    conn.commit()
    conn.close()
    log_audit(job_id, 'Job Archived', 'Job archived', session['user_id'], session['user_name'])
    flash('Job archived.', 'info')
    return redirect(url_for('home'))


@app.route('/job/<int:job_id>/draft/review', methods=['GET', 'POST'])
@role_required('foreman')
def draft_review(job_id):
    """Review and approve a draft job"""
    conn = get_db()
    job = conn.execute('SELECT * FROM jobs WHERE id = ? AND is_draft = 1', (job_id,)).fetchone()
    
    if not job:
        conn.close()
        flash('Draft job not found.', 'danger')
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        # Update job with any changes and approve
        conn.execute('''
            UPDATE jobs SET 
                number = ?, addendum = ?, description = ?, customer_name = ?,
                customer_po = ?, internal_po = ?, location = ?, current_ship_date = ?,
                priority = ?, blueprint_status = ?, is_draft = 0, 
                approved_by = ?, approved_at = ?
            WHERE id = ?
        ''', (
            request.form.get('number', '').strip(),
            request.form.get('addendum', '').strip(),
            request.form.get('description', '').strip(),
            request.form.get('customer_name', '').strip(),
            request.form.get('customer_po', '').strip(),
            request.form.get('internal_po', '').strip(),
            request.form.get('location', 'SG'),
            request.form.get('ship_date', ''),
            int(request.form.get('priority', 2)),
            request.form.get('blueprint_status', 'bid'),
            session['user_name'],
            now_iso(),
            job_id
        ))
        
        # Assign workcenters
        selected_workcenters = request.form.getlist('workcenters')
        if selected_workcenters:
            Job.set_workcenters(job_id, selected_workcenters, PROGRAMMING_DEPENDENT_WORKCENTERS)
        
        conn.commit()
        conn.close()
        
        log_audit(job_id, 'Draft Approved', f'Draft job approved by {session["user_name"]}', 
                 session['user_id'], session['user_name'])
        flash(f'Job #{job["number"]}{job["addendum"]} approved and activated.', 'success')
        return redirect(url_for('job_detail', job_id=job_id))
    
    conn.close()
    return render_template('job_form.html', job=job, edit_mode=True, current_workcenters=[], 
                          is_draft_review=True)


@app.route('/job/<int:job_id>/draft/reject', methods=['POST'])
@role_required('foreman')
def draft_reject(job_id):
    """Reject and delete a draft job"""
    conn = get_db()
    job = conn.execute('SELECT * FROM jobs WHERE id = ? AND is_draft = 1', (job_id,)).fetchone()
    
    if not job:
        conn.close()
        flash('Draft job not found.', 'danger')
        return redirect(url_for('home'))
    
    conn.execute('DELETE FROM jobs WHERE id = ?', (job_id,))
    conn.commit()
    conn.close()
    
    flash(f'Draft job #{job["number"]}{job["addendum"]} rejected and removed.', 'info')
    return redirect(url_for('home'))


@app.route('/job/<int:job_id>/blueprint-status', methods=['POST'])
@role_required('foreman')
def update_blueprint_status(job_id):
    """Update blueprint approval status"""
    new_status = request.form.get('blueprint_status')
    
    conn = get_db()
    conn.execute('UPDATE jobs SET blueprint_status = ? WHERE id = ?', (new_status, job_id))
    conn.commit()
    conn.close()
    
    log_audit(job_id, 'Blueprint Status', f'Blueprint status changed to {new_status}', 
             session['user_id'], session['user_name'])
    flash(f'Blueprint status updated to {get_blueprint_status_name(new_status)}.', 'success')
    return redirect(url_for('job_detail', job_id=job_id))


# ============== Bid Workflow Routes ==============

def get_bid_status_name(code):
    """Get display name for bid status code"""
    for c, name in BID_STATUSES:
        if c == code:
            return name
    return code


@app.route('/job/<int:job_id>/bid-status', methods=['POST'])
@role_required('estimator')
def update_bid_status(job_id):
    """Update bid status - Estimator only for Pre-Bid/Pending/Won/Lost"""
    new_status = request.form.get('bid_status')
    
    conn = get_db()
    job = conn.execute('SELECT * FROM jobs WHERE id = ?', (job_id,)).fetchone()
    
    if not job:
        conn.close()
        flash('Job not found.', 'danger')
        return redirect(url_for('home'))
    
    conn.execute('UPDATE jobs SET bid_status = ? WHERE id = ?', (new_status, job_id))
    conn.commit()
    conn.close()
    
    log_audit(job_id, 'Bid Status Changed', f'Bid status changed to {new_status}', 
             session['user_id'], session['user_name'])
    
    # Notify foreman if bid was won
    if new_status == 'won':
        create_notification_for_role('foreman', 'job_assigned', 
            f'Bid Won: #{job["number"]}{job["addendum"]}',
            f'Job #{job["number"]}{job["addendum"]} bid was won. Ready for workcenter assignment.',
            url_for('job_detail', job_id=job_id), job_id)
        flash(f'Bid marked as WON. Foreman notified for workcenter assignment.', 'success')
    elif new_status == 'lost':
        flash(f'Bid marked as LOST. Job will be archived.', 'info')
    else:
        flash(f'Bid status updated to {get_bid_status_name(new_status)}.', 'success')
    
    return redirect(url_for('job_detail', job_id=job_id))


@app.route('/job/<int:job_id>/release-production', methods=['POST'])
@role_required('foreman')
def release_to_production(job_id):
    """Foreman releases job to production - required before shop floor sees it"""
    conn = get_db()
    job = conn.execute('SELECT * FROM jobs WHERE id = ?', (job_id,)).fetchone()
    
    if not job:
        conn.close()
        flash('Job not found.', 'danger')
        return redirect(url_for('home'))
    
    # Check prerequisites
    if job['bid_status'] != 'won':
        conn.close()
        flash('Cannot release to production - bid not won yet.', 'danger')
        return redirect(url_for('job_detail', job_id=job_id))
    
    # Check if workcenters are assigned
    wc_count = conn.execute('SELECT COUNT(*) FROM job_workcenters WHERE job_id = ?', (job_id,)).fetchone()[0]
    if wc_count == 0:
        conn.close()
        flash('Cannot release to production - no workcenters assigned.', 'danger')
        return redirect(url_for('job_detail', job_id=job_id))
    
    conn.execute('''
        UPDATE jobs SET released_to_production = 1, released_by = ?, released_at = ?
        WHERE id = ?
    ''', (session['user_name'], now_iso(), job_id))
    conn.commit()
    conn.close()
    
    log_audit(job_id, 'Released to Production', f'Job released to production by {session["user_name"]}', 
             session['user_id'], session['user_name'])
    flash(f'Job #{job["number"]}{job["addendum"]} released to production!', 'success')
    return redirect(url_for('job_detail', job_id=job_id))


@app.route('/job/<int:job_id>/unrelease-production', methods=['POST'])
@role_required('foreman')
def unrelease_from_production(job_id):
    """Foreman pulls job back from production"""
    conn = get_db()
    conn.execute('''
        UPDATE jobs SET released_to_production = 0, released_by = NULL, released_at = NULL
        WHERE id = ?
    ''', (job_id,))
    conn.commit()
    conn.close()
    
    log_audit(job_id, 'Unreleased from Production', f'Job pulled back from production', 
             session['user_id'], session['user_name'])
    flash('Job pulled back from production.', 'warning')
    return redirect(url_for('job_detail', job_id=job_id))


@app.route('/job/<int:job_id>/material-received', methods=['POST'])
@role_required('manager')
def mark_material_received(job_id):
    """Mark that material has been received for a job"""
    conn = get_db()
    conn.execute('''
        UPDATE jobs SET material_received = 1, material_received_by = ?, material_received_at = ?
        WHERE id = ?
    ''', (session['user_name'], now_iso(), job_id))
    conn.commit()
    conn.close()
    
    log_audit(job_id, 'Material Received', f'Material marked as received', 
             session['user_id'], session['user_name'])
    
    # Notify foreman
    job = Job.get_by_id(job_id)
    create_notification_for_role('foreman', 'job_assigned',
        f'Material Received: #{job["number"]}{job["addendum"]}',
        f'Material received for job #{job["number"]}{job["addendum"]}. Ready for production release.',
        url_for('job_detail', job_id=job_id), job_id)
    
    flash('Material marked as received. Foreman notified.', 'success')
    return redirect(url_for('job_detail', job_id=job_id))


@app.route('/job/<int:job_id>/material-not-received', methods=['POST'])
@role_required('manager')
def mark_material_not_received(job_id):
    """Unmark material received"""
    conn = get_db()
    conn.execute('''
        UPDATE jobs SET material_received = 0, material_received_by = NULL, material_received_at = NULL
        WHERE id = ?
    ''', (job_id,))
    conn.commit()
    conn.close()
    
    log_audit(job_id, 'Material Status Reset', f'Material marked as NOT received', 
             session['user_id'], session['user_name'])
    flash('Material status reset.', 'info')
    return redirect(url_for('job_detail', job_id=job_id))


@app.route('/job/<int:job_id>/note', methods=['POST'])
@role_required('manager')
def job_add_note(job_id):
    """Add a note from the job detail page (not workcenter-specific)"""
    text = request.form.get('note_text', '').strip()
    if text:
        Note.create(job_id, text, session['user_id'], session['user_name'], workcenter_name='')
        log_audit(job_id, 'Note Added', 'General note added', session['user_id'], session['user_name'])
        flash('Note added.', 'success')
    else:
        flash('Note cannot be empty.', 'warning')
    return redirect(url_for('job_detail', job_id=job_id))


# ============== Workcenter Hold Routes ==============

@app.route('/job/<int:job_id>/workcenter/<workcenter>/hold', methods=['POST'])
@role_required('manager')
def workcenter_hold(job_id, workcenter):
    """Put a specific workcenter on hold for a job"""
    wc_display = workcenter.replace('_', ' ').replace('-', '/')
    reason = request.form.get('hold_reason', '')
    custom_reason = request.form.get('hold_reason_custom', '')
    
    conn = get_db()
    
    # Get job info for notification
    job = conn.execute('SELECT number, addendum FROM jobs WHERE id = ?', (job_id,)).fetchone()
    
    conn.execute('''
        UPDATE job_workcenters SET hold_status = 1, hold_reason = ?, hold_reason_custom = ?,
        hold_by = ?, hold_date = ?
        WHERE job_id = ? AND workcenter_name = ?
    ''', (reason, custom_reason, session['user_name'], now_iso(), job_id, wc_display))
    conn.commit()
    conn.close()
    
    log_audit(job_id, 'Workcenter Hold', f'{wc_display} put on hold: {reason} {custom_reason}', 
              session['user_id'], session['user_name'])
    
    # Send notifications
    job_label = f"#{job['number']}{job['addendum']}"
    notify_job_event(job_id, 'hold_placed', 
                    f"{wc_display} on hold: {reason or custom_reason or 'No reason specified'}",
                    session['user_id'])
    
    flash(f'{wc_display} placed on hold.', 'warning')
    
    return redirect(request.referrer or url_for('job_detail', job_id=job_id))


@app.route('/job/<int:job_id>/workcenter/<workcenter>/release-hold', methods=['POST'])
@role_required('manager')
def workcenter_release_hold(job_id, workcenter):
    """Release hold on a specific workcenter"""
    wc_display = workcenter.replace('_', ' ').replace('-', '/')
    
    conn = get_db()
    conn.execute('''
        UPDATE job_workcenters SET hold_status = 0, hold_reason = NULL, hold_reason_custom = NULL,
        hold_by = NULL, hold_date = NULL
        WHERE job_id = ? AND workcenter_name = ?
    ''', (job_id, wc_display))
    conn.commit()
    conn.close()
    
    log_audit(job_id, 'Workcenter Hold Released', f'{wc_display} hold released', 
              session['user_id'], session['user_name'])
    
    # Send notifications
    notify_job_event(job_id, 'hold_released', 
                    f"{wc_display} hold has been released",
                    session['user_id'])
    
    flash(f'{wc_display} hold released.', 'success')
    
    return redirect(request.referrer or url_for('job_detail', job_id=job_id))


# ============== Note Routes ==============

@app.route('/note/<int:note_id>/resolve', methods=['POST'])
@login_required
def note_resolve(note_id):
    """Mark a note as resolved"""
    Note.resolve(note_id, session['user_name'])
    flash('Note resolved.', 'success')
    return redirect(request.referrer or url_for('home'))


# ============== Workcenter Station Routes ==============

@app.route('/station/<workcenter>')
@login_required
def station(workcenter):
    # Convert URL-safe name back to display name
    wc_display = workcenter.replace('_', ' ').replace('-', '/')
    
    if wc_display not in WORKCENTERS:
        flash('Workcenter not found.', 'danger')
        return redirect(url_for('home'))
    
    location_filter = request.args.get('location', 'All')
    
    # Check if user can edit this workcenter
    can_edit = User.can_edit_workcenter(g.user, wc_display)
    
    # Check if this workcenter depends on Programming
    is_programming_dependent = wc_display in PROGRAMMING_DEPENDENT_WORKCENTERS
    
    # Check if this is a shop floor workcenter (requires release)
    is_shop_floor = wc_display in SHOP_FLOOR_WORKCENTERS
    
    # Get jobs for this workcenter (not on job-level hold, not archived, not draft)
    conn = get_db()
    
    # Build query - shop floor workcenters require released_to_production = 1
    base_query = '''
        SELECT j.*, jw.status, jw.start_timestamp, jw.finish_timestamp, 
               jw.elapsed_time, jw.started_by, jw.finished_by, 
               jw.hold_status as wc_hold, jw.hold_reason as wc_hold_reason,
               jw.hold_reason_custom as wc_hold_custom, jw.hold_by as wc_hold_by,
               jw.depends_on_programming
        FROM jobs j
        JOIN job_workcenters jw ON j.id = jw.job_id
        WHERE jw.workcenter_name = ? AND j.archived = 0 AND j.hold_status = 0 AND j.is_draft = 0
        AND j.bid_status = 'won'
    '''
    
    # Shop floor workcenters only see released jobs
    if is_shop_floor:
        base_query += ' AND j.released_to_production = 1'
    
    if location_filter == 'All':
        jobs = conn.execute(base_query + '''
            ORDER BY jw.hold_status ASC, j.priority DESC, j.current_ship_date ASC
        ''', (wc_display,)).fetchall()
    else:
        jobs = conn.execute(base_query + '''
            AND (j.location = ? OR j.location = 'SG+WW')
            ORDER BY jw.hold_status ASC, j.priority DESC, j.current_ship_date ASC
        ''', (wc_display, location_filter)).fetchall()
    
    # Get file counts for each job targeted to this workcenter
    job_ids = [j['id'] for j in jobs]
    file_counts = {}
    if job_ids:
        placeholders = ','.join('?' * len(job_ids))
        file_rows = conn.execute(f'''
            SELECT job_id, COUNT(*) as cnt FROM file_attachments 
            WHERE job_id IN ({placeholders}) AND target_workcenter = ?
            GROUP BY job_id
        ''', job_ids + [wc_display]).fetchall()
        file_counts = {row['job_id']: row['cnt'] for row in file_rows}
    
    # Check Programming status for dependent workcenters
    programming_status = {}
    if is_programming_dependent and job_ids:
        placeholders = ','.join('?' * len(job_ids))
        prog_rows = conn.execute(f'''
            SELECT job_id, status FROM job_workcenters 
            WHERE job_id IN ({placeholders}) AND workcenter_name = 'Programming'
        ''', job_ids).fetchall()
        programming_status = {row['job_id']: row['status'] for row in prog_rows}
    
    conn.close()
    
    # Add file counts and blocking status to jobs
    jobs_with_files = []
    for j in jobs:
        j_dict = dict(j)
        j_dict['targeted_files'] = file_counts.get(j['id'], 0)
        
        # Check if job is blocked
        j_dict['blocked'] = False
        j_dict['block_reason'] = None
        
        # Check blueprint status for programming-dependent workcenters
        if is_programming_dependent:
            if j['blueprint_status'] != 'approved':
                j_dict['blocked'] = True
                j_dict['block_reason'] = 'Blueprints not approved'
            elif programming_status.get(j['id'], 0) != 2:
                j_dict['blocked'] = True
                j_dict['block_reason'] = 'Programming not complete'
        
        jobs_with_files.append(j_dict)
    
    pending_jobs = [j for j in jobs_with_files if j['status'] < 2 and not j['wc_hold']]
    completed_jobs = [j for j in jobs_with_files if j['status'] == 2]
    held_jobs = [j for j in jobs_with_files if j['wc_hold']]
    
    return render_template('station.html', 
                          workcenter=wc_display,
                          workcenter_url=workcenter,
                          pending_jobs=pending_jobs,
                          completed_jobs=completed_jobs,
                          held_jobs=held_jobs,
                          can_edit=can_edit,
                          location_filter=location_filter)


@app.route('/station/<workcenter>/update/<int:job_id>', methods=['POST'])
@login_required
def station_update(workcenter, job_id):
    wc_display = workcenter.replace('_', ' ').replace('-', '/')
    
    if not User.can_edit_workcenter(g.user, wc_display):
        flash('You do not have permission to update this workcenter.', 'danger')
        return redirect(url_for('station', workcenter=workcenter))
    
    action = request.form.get('action')
    location = request.args.get('location', 'All')
    
    if action == 'start':
        Job.update_workcenter_status(job_id, wc_display, 1, session['user_name'])
        log_audit(job_id, 'Work Started', f'{wc_display} started', session['user_id'], session['user_name'])
        flash('Job started.', 'success')
    elif action == 'complete':
        Job.update_workcenter_status(job_id, wc_display, 2, session['user_name'])
        log_audit(job_id, 'Work Completed', f'{wc_display} completed', session['user_id'], session['user_name'])
        flash('Job completed.', 'success')
    elif action == 'reset':
        Job.update_workcenter_status(job_id, wc_display, 0, session['user_name'])
        log_audit(job_id, 'Status Reset', f'{wc_display} reset to not started', session['user_id'], session['user_name'])
        flash('Status reset.', 'info')
    
    return redirect(url_for('station', workcenter=workcenter, location=location))


@app.route('/station/<workcenter>/note/<int:job_id>', methods=['POST'])
@login_required
def station_add_note(workcenter, job_id):
    wc_display = workcenter.replace('_', ' ').replace('-', '/')
    
    if not User.can_edit_workcenter(g.user, wc_display):
        flash('You do not have permission to add notes to this workcenter.', 'danger')
        return redirect(url_for('station', workcenter=workcenter))
    
    text = request.form.get('note_text', '').strip()
    if text:
        Note.create(job_id, text, session['user_id'], session['user_name'], wc_display)
        log_audit(job_id, 'Note Added', f'Note added to {wc_display}', session['user_id'], session['user_name'])
        flash('Note added.', 'success')
    
    return redirect(url_for('station', workcenter=workcenter, location=request.args.get('location', 'All')))


# ============== TV Display Routes ==============

@app.route('/tv')
def tv_display():
    """Main TV display - Job Status Overview"""
    location_filter = request.args.get('location', 'All')
    
    # Get all active jobs
    jobs = Job.get_active_jobs(location_filter)
    
    conn = get_db()
    
    # For each job, get workcenter statuses, notes, and calculate progress
    job_data = []
    for job in jobs:
        wcs = Job.get_workcenters(job['id'])
        
        # Build a lookup of workcenter statuses for dependency checking
        wc_raw_status = {wc['workcenter_name']: wc for wc in wcs}
        
        # Helper to check if a workcenter is complete
        def is_complete(wc_name):
            return wc_name in wc_raw_status and wc_raw_status[wc_name]['status'] == 2
        
        # Helper to check if ALL assigned workcenters from a list are complete
        def all_assigned_complete(wc_names):
            assigned = [name for name in wc_names if name in wc_raw_status]
            if not assigned:
                return True  # If none assigned, consider it "done"
            return all(is_complete(name) for name in assigned)
        
        # Define workcenter groups
        # Cutting and drilling/forming can run in parallel - all need Programming + blueprints
        cutting_wcs = ['Python', 'Plasma Table', 'Saw', 'Vernon']
        drilling_forming_wcs = ['Dragon', 'Clipper', 'Brake', 'Shear']
        pre_fabrication_wcs = cutting_wcs + drilling_forming_wcs
        
        # Build wc_status dict with blocked logic
        # Status: 'blocked' = gray, 0 = red (ready), 1 = yellow (in progress), 2 = green (complete)
        wc_status = {}
        for wc in wcs:
            wc_name = wc['workcenter_name']
            
            # If on hold, always blocked
            if wc['hold_status']:
                wc_status[wc_name] = 'blocked'
                continue
            
            # If already in progress or complete, use actual status
            if wc['status'] >= 1:
                wc_status[wc_name] = wc['status']
                continue
            
            # Status is 0 (not started) - check if blocked by dependencies
            is_blocked = False
            
            # Cutting workcenters: blocked if Programming not complete OR blueprints not approved
            if wc_name in cutting_wcs:
                if job['blueprint_status'] != 'approved':
                    is_blocked = True
                elif not is_complete('Programming'):
                    is_blocked = True
            
            # Drilling/forming workcenters: ALSO just need Programming + blueprints (parallel with cutting)
            elif wc_name in drilling_forming_wcs:
                if job['blueprint_status'] != 'approved':
                    is_blocked = True
                elif not is_complete('Programming'):
                    is_blocked = True
            
            # Fabrication: blocked if all assigned cutting AND drilling/forming not complete
            elif wc_name == 'Fabrication':
                if not all_assigned_complete(pre_fabrication_wcs):
                    is_blocked = True
            
            # Sandblasting: blocked if Fabrication not complete
            elif wc_name == 'Sand Blasting' or wc_name == 'Sandblasting':
                if not is_complete('Fabrication'):
                    is_blocked = True
            
            # Paint: blocked if Sandblasting not complete
            elif wc_name == 'Paint':
                sandblast_complete = is_complete('Sand Blasting') or is_complete('Sandblasting')
                if not sandblast_complete:
                    is_blocked = True
            
            # Hardware: blocked if Purchasing not complete
            elif wc_name == 'Hardware':
                if not is_complete('Purchasing'):
                    is_blocked = True
            
            wc_status[wc_name] = 'blocked' if is_blocked else wc['status']
        
        # Calculate progress
        assigned_count = len(wcs)
        complete_count = sum(1 for wc in wcs if wc['status'] == 2)
        complete_pct = round((complete_count / assigned_count) * 100) if assigned_count > 0 else 0
        
        # Get recent notes
        notes = conn.execute('''
            SELECT text, user_name, timestamp FROM notes 
            WHERE job_id = ? ORDER BY timestamp DESC LIMIT 3
        ''', (job['id'],)).fetchall()
        
        # Check if job has any hold
        on_hold = conn.execute('''
            SELECT 1 FROM job_workcenters WHERE job_id = ? AND hold_status = 1 LIMIT 1
        ''', (job['id'],)).fetchone()
        
        job_dict = dict(job)
        job_dict['on_hold'] = on_hold is not None
        
        job_data.append({
            'job': job_dict,
            'wc_status': wc_status,
            'assigned_count': assigned_count,
            'complete_pct': complete_pct,
            'notes': notes
        })
    
    # Get custom TV boards for navigation
    tv_boards = conn.execute('SELECT id, name FROM tv_displays ORDER BY name').fetchall()
    conn.close()
    
    return render_template('tv_display.html', 
                          job_data=job_data,
                          all_workcenters=WORKCENTERS,
                          location_filter=location_filter,
                          display_type='overview',
                          tv_boards=tv_boards)


@app.route('/tv/workcenter/<workcenter>')
def tv_workcenter(workcenter):
    """TV display for single workcenter"""
    wc_display = workcenter.replace('_', ' ').replace('-', '/')
    location_filter = request.args.get('location', 'All')
    
    conn = get_db()
    
    if location_filter == 'All':
        jobs = conn.execute('''
            SELECT j.*, jw.status, jw.started_by
            FROM jobs j
            JOIN job_workcenters jw ON j.id = jw.job_id
            WHERE jw.workcenter_name = ? AND j.archived = 0 AND j.hold_status = 0 AND jw.hold_status = 0
            ORDER BY j.priority DESC, j.current_ship_date ASC
        ''', (wc_display,)).fetchall()
    else:
        jobs = conn.execute('''
            SELECT j.*, jw.status, jw.started_by
            FROM jobs j
            JOIN job_workcenters jw ON j.id = jw.job_id
            WHERE jw.workcenter_name = ? AND j.archived = 0 AND j.hold_status = 0 AND jw.hold_status = 0
            AND (j.location = ? OR j.location = 'SG+WW')
            ORDER BY j.priority DESC, j.current_ship_date ASC
        ''', (wc_display, location_filter)).fetchall()
    
    tv_boards = conn.execute('SELECT id, name FROM tv_displays ORDER BY name').fetchall()
    conn.close()
    
    pending = [j for j in jobs if j['status'] < 2]
    
    return render_template('tv_display.html',
                          workcenter=wc_display,
                          jobs=pending,
                          location_filter=location_filter,
                          display_type='workcenter',
                          tv_boards=tv_boards)


@app.route('/tv/board/<int:board_id>')
def tv_board(board_id):
    """TV display for custom multi-workcenter board"""
    conn = get_db()
    
    board = conn.execute('SELECT * FROM tv_displays WHERE id = ?', (board_id,)).fetchone()
    if not board:
        flash('TV Board not found.', 'danger')
        return redirect(url_for('tv_display'))
    
    location_filter = request.args.get('location', board['location_filter'])
    
    # Parse workcenters JSON
    try:
        selected_workcenters = json.loads(board['workcenters'])
    except:
        selected_workcenters = []
    
    if not selected_workcenters:
        flash('No workcenters configured for this board.', 'warning')
        return redirect(url_for('tv_display'))
    
    # Get jobs for each workcenter
    columns = {}
    for wc in selected_workcenters:
        if location_filter == 'All':
            jobs = conn.execute('''
                SELECT j.*, jw.status, jw.started_by
                FROM jobs j
                JOIN job_workcenters jw ON j.id = jw.job_id
                WHERE jw.workcenter_name = ? AND j.archived = 0 AND j.hold_status = 0 AND jw.hold_status = 0
                ORDER BY j.priority DESC, j.current_ship_date ASC
                LIMIT 10
            ''', (wc,)).fetchall()
        else:
            jobs = conn.execute('''
                SELECT j.*, jw.status, jw.started_by
                FROM jobs j
                JOIN job_workcenters jw ON j.id = jw.job_id
                WHERE jw.workcenter_name = ? AND j.archived = 0 AND j.hold_status = 0 AND jw.hold_status = 0
                AND (j.location = ? OR j.location = 'SG+WW')
                ORDER BY j.priority DESC, j.current_ship_date ASC
                LIMIT 10
            ''', (wc, location_filter)).fetchall()
        
        columns[wc] = [j for j in jobs if j['status'] < 2]
    
    tv_boards = conn.execute('SELECT id, name FROM tv_displays ORDER BY name').fetchall()
    conn.close()
    
    return render_template('tv_display.html',
                          board=board,
                          columns=columns,
                          selected_workcenters=selected_workcenters,
                          location_filter=location_filter,
                          display_type='board',
                          tv_boards=tv_boards)


# ============== TV Board Admin Routes ==============

@app.route('/admin/tv-boards')
@role_required('foreman')
def admin_tv_boards():
    """Manage TV display boards"""
    conn = get_db()
    boards = conn.execute('SELECT * FROM tv_displays ORDER BY name').fetchall()
    conn.close()
    
    # Parse workcenters for each board
    boards_data = []
    for b in boards:
        try:
            wcs = json.loads(b['workcenters'])
        except:
            wcs = []
        boards_data.append({
            'id': b['id'],
            'name': b['name'],
            'workcenters': wcs,
            'location_filter': b['location_filter']
        })
    
    return render_template('admin_tv_boards.html', boards=boards_data)


@app.route('/admin/tv-board/new', methods=['GET', 'POST'])
@role_required('foreman')
def admin_tv_board_new():
    """Create new TV display board"""
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        location_filter = request.form.get('location_filter', 'All')
        selected_wcs = request.form.getlist('workcenters')
        
        if not name:
            flash('Board name is required.', 'danger')
            return render_template('admin_tv_board_form.html', board=None)
        
        if not selected_wcs:
            flash('Select at least one workcenter.', 'danger')
            return render_template('admin_tv_board_form.html', board=None)
        
        if len(selected_wcs) > 6:
            flash('Maximum 6 workcenters per board.', 'danger')
            return render_template('admin_tv_board_form.html', board=None)
        
        conn = get_db()
        conn.execute('''
            INSERT INTO tv_displays (name, workcenters, location_filter, created_at)
            VALUES (?, ?, ?, ?)
        ''', (name, json.dumps(selected_wcs), location_filter, now_iso()))
        conn.commit()
        conn.close()
        
        flash(f'TV Board "{name}" created.', 'success')
        return redirect(url_for('admin_tv_boards'))
    
    return render_template('admin_tv_board_form.html', board=None)


@app.route('/admin/tv-board/<int:board_id>/edit', methods=['GET', 'POST'])
@role_required('foreman')
def admin_tv_board_edit(board_id):
    """Edit TV display board"""
    conn = get_db()
    board = conn.execute('SELECT * FROM tv_displays WHERE id = ?', (board_id,)).fetchone()
    
    if not board:
        conn.close()
        flash('Board not found.', 'danger')
        return redirect(url_for('admin_tv_boards'))
    
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        location_filter = request.form.get('location_filter', 'All')
        selected_wcs = request.form.getlist('workcenters')
        
        if not name:
            flash('Board name is required.', 'danger')
            return render_template('admin_tv_board_form.html', board=board)
        
        if not selected_wcs:
            flash('Select at least one workcenter.', 'danger')
            return render_template('admin_tv_board_form.html', board=board)
        
        if len(selected_wcs) > 6:
            flash('Maximum 6 workcenters per board.', 'danger')
            return render_template('admin_tv_board_form.html', board=board)
        
        conn.execute('''
            UPDATE tv_displays SET name = ?, workcenters = ?, location_filter = ?
            WHERE id = ?
        ''', (name, json.dumps(selected_wcs), location_filter, board_id))
        conn.commit()
        conn.close()
        
        flash(f'TV Board "{name}" updated.', 'success')
        return redirect(url_for('admin_tv_boards'))
    
    # Parse current workcenters
    try:
        current_wcs = json.loads(board['workcenters'])
    except:
        current_wcs = []
    
    conn.close()
    return render_template('admin_tv_board_form.html', board=board, current_workcenters=current_wcs)


@app.route('/admin/tv-board/<int:board_id>/delete', methods=['POST'])
@role_required('foreman')
def admin_tv_board_delete(board_id):
    """Delete TV display board"""
    conn = get_db()
    conn.execute('DELETE FROM tv_displays WHERE id = ?', (board_id,))
    conn.commit()
    conn.close()
    
    flash('TV Board deleted.', 'info')
    return redirect(url_for('admin_tv_boards'))


# ============== Admin Routes ==============

@app.route('/admin/users')
@role_required('admin')
def admin_users():
    conn = get_db()
    users = conn.execute('SELECT * FROM users ORDER BY last_name, first_name').fetchall()
    conn.close()
    return render_template('admin_users.html', users=users)


@app.route('/admin/user/new', methods=['GET', 'POST'])
@role_required('admin')
def admin_user_new():
    if request.method == 'POST':
        employee_id = request.form.get('employee_id', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        email = request.form.get('email', '').strip()
        role = request.form.get('role', 'worker')
        location = request.form.get('location', 'SG')
        
        if not all([username, password, first_name, last_name]):
            flash('All required fields must be filled.', 'danger')
            return render_template('admin_user_form.html', user=None, prefs={})
        
        user_id = User.create(employee_id, username, password, first_name, last_name, role, location)
        
        if user_id:
            # Update email
            conn = get_db()
            conn.execute('UPDATE users SET email = ? WHERE id = ?', (email, user_id))
            
            # Assign workcenters for workers
            if role == 'worker':
                assigned_wcs = request.form.getlist('workcenters')
                User.set_assigned_workcenters(user_id, assigned_wcs)
            
            # Set notification preferences
            conn.execute('''
                INSERT OR REPLACE INTO notification_preferences 
                (user_id, email_enabled, email_job_assigned, email_hold_placed, email_hold_released,
                 email_job_completed, email_po_received, email_mention, inapp_enabled)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                user_id,
                1 if request.form.get('email_enabled') else 0,
                1 if request.form.get('email_job_assigned') else 0,
                1 if request.form.get('email_hold_placed') else 0,
                1 if request.form.get('email_hold_released') else 0,
                1 if request.form.get('email_job_completed') else 0,
                1 if request.form.get('email_po_received') else 0,
                1 if request.form.get('email_mention') else 0,
                1 if request.form.get('inapp_enabled') else 0
            ))
            conn.commit()
            conn.close()
            
            flash(f'User {username} created successfully.', 'success')
            return redirect(url_for('admin_users'))
        else:
            flash('Username or Employee ID already exists.', 'danger')
    
    # Default preferences for new user (all on)
    default_prefs = {
        'email_enabled': 1, 'email_job_assigned': 1, 'email_hold_placed': 1,
        'email_hold_released': 1, 'email_job_completed': 1, 'email_po_received': 1,
        'email_mention': 1, 'inapp_enabled': 1
    }
    return render_template('admin_user_form.html', user=None, prefs=default_prefs)


@app.route('/admin/user/<int:user_id>/edit', methods=['GET', 'POST'])
@role_required('admin')
def admin_user_edit(user_id):
    user = User.get_by_id(user_id)
    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('admin_users'))
    
    if request.method == 'POST':
        conn = get_db()
        
        # Update basic info including email
        conn.execute('''
            UPDATE users SET employee_id = ?, first_name = ?, last_name = ?, 
            email = ?, role = ?, location = ?, active = ? WHERE id = ?
        ''', (
            request.form.get('employee_id', '').strip(),
            request.form.get('first_name', '').strip(),
            request.form.get('last_name', '').strip(),
            request.form.get('email', '').strip(),
            request.form.get('role', 'worker'),
            request.form.get('location', 'SG'),
            1 if request.form.get('active') == '1' else 0,
            user_id
        ))
        
        # Update password if provided
        new_password = request.form.get('password', '').strip()
        if new_password:
            from werkzeug.security import generate_password_hash
            conn.execute('UPDATE users SET password_hash = ? WHERE id = ?', 
                        (generate_password_hash(new_password), user_id))
        
        # Update notification preferences
        conn.execute('''
            INSERT OR REPLACE INTO notification_preferences 
            (user_id, email_enabled, email_job_assigned, email_hold_placed, email_hold_released,
             email_job_completed, email_po_received, email_mention, inapp_enabled)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            user_id,
            1 if request.form.get('email_enabled') else 0,
            1 if request.form.get('email_job_assigned') else 0,
            1 if request.form.get('email_hold_placed') else 0,
            1 if request.form.get('email_hold_released') else 0,
            1 if request.form.get('email_job_completed') else 0,
            1 if request.form.get('email_po_received') else 0,
            1 if request.form.get('email_mention') else 0,
            1 if request.form.get('inapp_enabled') else 0
        ))
        
        conn.commit()
        conn.close()
        
        # Update workcenter assignments
        if request.form.get('role') == 'worker':
            assigned_wcs = request.form.getlist('workcenters')
            User.set_assigned_workcenters(user_id, assigned_wcs)
        
        flash('User updated successfully.', 'success')
        return redirect(url_for('admin_users'))
    
    assigned_wcs = User.get_assigned_workcenters(user_id)
    prefs = get_user_notification_prefs(user_id)
    return render_template('admin_user_form.html', user=user, assigned_workcenters=assigned_wcs, prefs=prefs)


# ============== Search Route ==============

@app.route('/search')
@login_required
def search():
    query = request.args.get('q', '').strip()
    results = []
    
    if query:
        results = Job.search(query)
    
    return render_template('search.html', query=query, results=results)


# ============== API Routes (for AJAX) ==============

@app.route('/api/job/<int:job_id>/notes')
@login_required
def api_job_notes(job_id):
    notes = Note.get_for_job(job_id)
    return jsonify([dict(n) for n in notes])


# ============== Shipping / Yard Routes ==============

@app.route('/shipping')
@role_required('manager')
def shipping_dashboard():
    """Main shipping dashboard"""
    conn = get_db()
    from datetime import datetime, timedelta
    today = datetime.now().strftime('%Y-%m-%d')
    
    # Stats
    pending_inbound = conn.execute('''
        SELECT COUNT(*) FROM bills_of_lading WHERE shipment_type = 'inbound' AND status = 'pending'
    ''').fetchone()[0]
    
    pending_outbound = conn.execute('''
        SELECT COUNT(*) FROM bills_of_lading WHERE shipment_type = 'outbound' AND status IN ('pending', 'shipped')
    ''').fetchone()[0]
    
    at_galvanizer = conn.execute('''
        SELECT COUNT(*) FROM galvanizing WHERE status = 'at_galv'
    ''').fetchone()[0]
    
    expected_today = conn.execute('''
        SELECT COUNT(*) FROM bills_of_lading WHERE received_date IS NULL AND ship_date <= ?
    ''', (today,)).fetchone()[0]
    
    # Galvanizing sections
    galv_ready = conn.execute('''
        SELECT jw.job_id, j.number as job_number, j.addendum as job_addendum, 
               j.description as job_description, v.name as vendor_name,
               st.id as truck_id, st.scheduled_date as truck_date, st.status as truck_status,
               c.name as truck_carrier
        FROM job_workcenters jw
        JOIN jobs j ON jw.job_id = j.id
        LEFT JOIN galvanizing g ON g.job_id = j.id AND g.status != 'received'
        LEFT JOIN vendors v ON v.id = g.vendor_id
        LEFT JOIN truck_jobs tj ON tj.job_id = j.id
        LEFT JOIN scheduled_trucks st ON tj.truck_id = st.id AND st.truck_type = 'galvanizing' AND st.status != 'complete' AND st.status != 'cancelled'
        LEFT JOIN carriers c ON st.carrier_id = c.id
        WHERE jw.workcenter_name = 'Galvanizing' AND jw.status = 1 AND g.id IS NULL
        AND j.archived = 0
    ''').fetchall()
    
    galv_at = conn.execute('''
        SELECT g.*, j.number as job_number, j.addendum as job_addendum, v.name as vendor_name,
               CASE WHEN g.expected_return < ? THEN 1 ELSE 0 END as is_overdue,
               st.id as return_truck_id, st.scheduled_date as return_truck_date, 
               st.status as return_truck_status, rc.name as return_truck_carrier
        FROM galvanizing g
        JOIN jobs j ON g.job_id = j.id
        LEFT JOIN vendors v ON g.vendor_id = v.id
        LEFT JOIN truck_jobs tj ON tj.job_id = j.id
        LEFT JOIN scheduled_trucks st ON tj.truck_id = st.id AND st.truck_type = 'galvanizing' AND st.direction = 'inbound' AND st.status != 'complete' AND st.status != 'cancelled'
        LEFT JOIN carriers rc ON st.carrier_id = rc.id
        WHERE g.status = 'at_galv'
        ORDER BY g.expected_return ASC
    ''', (today,)).fetchall()
    
    galv_returning = conn.execute('''
        SELECT g.*, j.number as job_number, j.addendum as job_addendum, 
               v.name as vendor_name, c.name as carrier_name
        FROM galvanizing g
        JOIN jobs j ON g.job_id = j.id
        LEFT JOIN vendors v ON g.vendor_id = v.id
        LEFT JOIN carriers c ON g.carrier_id = c.id
        WHERE g.status = 'returning'
        ORDER BY g.expected_return ASC
    ''').fetchall()
    
    # Recent BoLs
    recent_bols = conn.execute('''
        SELECT b.*, c.name as carrier_name,
               (SELECT COUNT(*) FROM bol_jobs WHERE bol_id = b.id) as job_count
        FROM bills_of_lading b
        LEFT JOIN carriers c ON b.carrier_id = c.id
        ORDER BY b.created_at DESC
        LIMIT 10
    ''').fetchall()
    
    # Heat number issues
    heat_issues = conn.execute('''
        SELECT h.*, j.number as job_number
        FROM heat_numbers h
        LEFT JOIN jobs j ON h.job_id = j.id
        WHERE h.mill_cert_path IS NULL
        LIMIT 10
    ''').fetchall()
    
    # ============== TRUCK DATA ==============
    week_end = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
    
    # Today's trucks - inbound
    trucks_today_inbound = conn.execute('''
        SELECT t.*, c.name as carrier_name,
               (SELECT COUNT(*) FROM truck_jobs WHERE truck_id = t.id) as job_count
        FROM scheduled_trucks t
        LEFT JOIN carriers c ON t.carrier_id = c.id
        WHERE t.scheduled_date = ? AND t.direction = 'inbound'
        AND t.status != 'cancelled'
        ORDER BY t.time_window ASC
    ''', (today,)).fetchall()
    
    # Today's trucks - outbound
    trucks_today_outbound = conn.execute('''
        SELECT t.*, c.name as carrier_name,
               (SELECT COUNT(*) FROM truck_jobs WHERE truck_id = t.id) as job_count
        FROM scheduled_trucks t
        LEFT JOIN carriers c ON t.carrier_id = c.id
        WHERE t.scheduled_date = ? AND t.direction = 'outbound'
        AND t.status != 'cancelled'
        ORDER BY t.time_window ASC
    ''', (today,)).fetchall()
    
    # Trucks currently at dock (loading/unloading)
    trucks_at_dock = conn.execute('''
        SELECT t.*, c.name as carrier_name,
               (SELECT COUNT(*) FROM truck_jobs WHERE truck_id = t.id) as job_count
        FROM scheduled_trucks t
        LEFT JOIN carriers c ON t.carrier_id = c.id
        WHERE t.status = 'loading_unloading'
        ORDER BY t.scheduled_date ASC
    ''').fetchall()
    
    # Upcoming trucks (next 7 days, excluding today)
    upcoming_trucks = conn.execute('''
        SELECT t.*, c.name as carrier_name,
               (SELECT COUNT(*) FROM truck_jobs WHERE truck_id = t.id) as job_count
        FROM scheduled_trucks t
        LEFT JOIN carriers c ON t.carrier_id = c.id
        WHERE t.scheduled_date > ? AND t.scheduled_date <= ?
        AND t.status NOT IN ('complete', 'cancelled')
        ORDER BY t.scheduled_date ASC, t.time_window ASC
        LIMIT 10
    ''', (today, week_end)).fetchall()
    
    # Truck counts by status
    truck_count_scheduled = conn.execute('''
        SELECT COUNT(*) FROM scheduled_trucks WHERE status = 'scheduled'
    ''').fetchone()[0]
    
    truck_count_expected = conn.execute('''
        SELECT COUNT(*) FROM scheduled_trucks WHERE status = 'expected_arrival'
    ''').fetchone()[0]
    
    truck_count_at_dock = len(trucks_at_dock)
    
    conn.close()
    
    return render_template('shipping_dashboard.html',
                          pending_inbound=pending_inbound,
                          pending_outbound=pending_outbound,
                          at_galvanizer=at_galvanizer,
                          expected_today=expected_today,
                          galv_ready=galv_ready,
                          galv_at=galv_at,
                          galv_returning=galv_returning,
                          recent_bols=recent_bols,
                          heat_issues=heat_issues,
                          trucks_today_inbound=trucks_today_inbound,
                          trucks_today_outbound=trucks_today_outbound,
                          trucks_at_dock=trucks_at_dock,
                          upcoming_trucks=upcoming_trucks,
                          truck_count_scheduled=truck_count_scheduled,
                          truck_count_expected=truck_count_expected,
                          truck_count_at_dock=truck_count_at_dock,
                          today=today,
                          bol_filter='all')


@app.route('/shipping/bol')
@role_required('manager')
def bol_list():
    """List all bills of lading"""
    type_filter = request.args.get('type', 'all')
    status_filter = request.args.get('status', 'all')
    search_query = request.args.get('q', '')
    
    conn = get_db()
    
    query = '''
        SELECT b.*, c.name as carrier_name,
               (SELECT COUNT(*) FROM bol_jobs WHERE bol_id = b.id) as job_count
        FROM bills_of_lading b
        LEFT JOIN carriers c ON b.carrier_id = c.id
        WHERE 1=1
    '''
    params = []
    
    if type_filter != 'all':
        query += ' AND b.shipment_type = ?'
        params.append(type_filter)
    
    if status_filter != 'all':
        query += ' AND b.status = ?'
        params.append(status_filter)
    
    if search_query:
        query += ' AND (b.bol_number LIKE ? OR EXISTS (SELECT 1 FROM bol_jobs bj JOIN jobs j ON bj.job_id = j.id WHERE bj.bol_id = b.id AND (j.number || j.addendum) LIKE ?))'
        params.extend([f'%{search_query}%', f'%{search_query}%'])
    
    query += ' ORDER BY b.created_at DESC'
    
    bols = conn.execute(query, params).fetchall()
    conn.close()
    
    return render_template('bol_list.html', bols=bols, type_filter=type_filter, 
                          status_filter=status_filter, search_query=search_query)


@app.route('/shipping/bol/new', methods=['GET', 'POST'])
@role_required('manager')
def bol_new():
    """Create new bill of lading"""
    conn = get_db()
    
    if request.method == 'POST':
        bol_number = request.form.get('bol_number', '').strip()
        shipment_type = request.form.get('shipment_type')
        
        conn.execute('''
            INSERT INTO bills_of_lading (bol_number, shipment_type, order_date, ship_date, 
                received_date, expected_return, carrier_id, vendor_id, destination, transfer_to,
                weight, notes, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            bol_number, shipment_type,
            request.form.get('order_date') or None,
            request.form.get('ship_date') or None,
            request.form.get('received_date') or None,
            request.form.get('expected_return') or None,
            request.form.get('carrier_id') or None,
            request.form.get('vendor_id') or None,
            request.form.get('destination') or None,
            request.form.get('transfer_to') or None,
            request.form.get('weight') or None,
            request.form.get('notes') or None,
            session['user_name'],
            now_iso()
        ))
        bol_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        
        # Attach jobs
        for job_id in request.form.getlist('jobs'):
            conn.execute('INSERT OR IGNORE INTO bol_jobs (bol_id, job_id) VALUES (?, ?)', (bol_id, job_id))
        
        # Handle file upload
        if 'attachment' in request.files:
            file = request.files['attachment']
            if file and file.filename:
                from werkzeug.utils import secure_filename
                filename = secure_filename(f"bol_{bol_id}_{file.filename}")
                file.save(os.path.join(Config.UPLOAD_FOLDER, filename))
                conn.execute('UPDATE bills_of_lading SET attachment_path = ? WHERE id = ?', (filename, bol_id))
        
        conn.commit()
        conn.close()
        
        flash(f'BoL #{bol_number} created.', 'success')
        return redirect(url_for('bol_detail', bol_id=bol_id))
    
    carriers = conn.execute('SELECT * FROM carriers WHERE active = 1 ORDER BY name').fetchall()
    vendors = conn.execute('SELECT * FROM vendors WHERE active = 1 ORDER BY name').fetchall()
    available_jobs = conn.execute('SELECT * FROM jobs WHERE archived = 0 ORDER BY number').fetchall()
    conn.close()
    
    return render_template('bol_form.html', bol=None, carriers=carriers, vendors=vendors, 
                          available_jobs=available_jobs, bol_jobs=[])


@app.route('/shipping/bol/<int:bol_id>')
@role_required('manager')
def bol_detail(bol_id):
    """View bill of lading details"""
    conn = get_db()
    
    bol = conn.execute('SELECT * FROM bills_of_lading WHERE id = ?', (bol_id,)).fetchone()
    if not bol:
        conn.close()
        flash('BoL not found.', 'danger')
        return redirect(url_for('shipping_dashboard'))
    
    carrier = conn.execute('SELECT * FROM carriers WHERE id = ?', (bol['carrier_id'],)).fetchone() if bol['carrier_id'] else None
    vendor = conn.execute('SELECT * FROM vendors WHERE id = ?', (bol['vendor_id'],)).fetchone() if bol['vendor_id'] else None
    
    jobs = conn.execute('''
        SELECT j.* FROM jobs j
        JOIN bol_jobs bj ON j.id = bj.job_id
        WHERE bj.bol_id = ?
    ''', (bol_id,)).fetchall()
    
    heat_numbers = conn.execute('''
        SELECT h.*, j.number as job_number, j.addendum as job_addendum
        FROM heat_numbers h
        LEFT JOIN jobs j ON h.job_id = j.id
        WHERE h.bol_id = ?
    ''', (bol_id,)).fetchall()
    
    conn.close()
    
    return render_template('bol_detail.html', bol=bol, carrier=carrier, vendor=vendor,
                          jobs=jobs, heat_numbers=heat_numbers)


@app.route('/shipping/bol/<int:bol_id>/edit', methods=['GET', 'POST'])
@role_required('manager')
def bol_edit(bol_id):
    """Edit bill of lading"""
    conn = get_db()
    bol = conn.execute('SELECT * FROM bills_of_lading WHERE id = ?', (bol_id,)).fetchone()
    
    if not bol:
        conn.close()
        flash('BoL not found.', 'danger')
        return redirect(url_for('shipping_dashboard'))
    
    if request.method == 'POST':
        conn.execute('''
            UPDATE bills_of_lading SET bol_number = ?, shipment_type = ?, order_date = ?,
            ship_date = ?, received_date = ?, expected_return = ?, carrier_id = ?, vendor_id = ?,
            destination = ?, transfer_to = ?, weight = ?, notes = ?
            WHERE id = ?
        ''', (
            request.form.get('bol_number', '').strip(),
            request.form.get('shipment_type'),
            request.form.get('order_date') or None,
            request.form.get('ship_date') or None,
            request.form.get('received_date') or None,
            request.form.get('expected_return') or None,
            request.form.get('carrier_id') or None,
            request.form.get('vendor_id') or None,
            request.form.get('destination') or None,
            request.form.get('transfer_to') or None,
            request.form.get('weight') or None,
            request.form.get('notes') or None,
            bol_id
        ))
        
        # Update jobs
        conn.execute('DELETE FROM bol_jobs WHERE bol_id = ?', (bol_id,))
        for job_id in request.form.getlist('jobs'):
            conn.execute('INSERT OR IGNORE INTO bol_jobs (bol_id, job_id) VALUES (?, ?)', (bol_id, job_id))
        
        conn.commit()
        conn.close()
        
        flash('BoL updated.', 'success')
        return redirect(url_for('bol_detail', bol_id=bol_id))
    
    carriers = conn.execute('SELECT * FROM carriers WHERE active = 1 ORDER BY name').fetchall()
    vendors = conn.execute('SELECT * FROM vendors WHERE active = 1 ORDER BY name').fetchall()
    available_jobs = conn.execute('SELECT * FROM jobs WHERE archived = 0 ORDER BY number').fetchall()
    bol_jobs = [row['job_id'] for row in conn.execute('SELECT job_id FROM bol_jobs WHERE bol_id = ?', (bol_id,)).fetchall()]
    conn.close()
    
    return render_template('bol_form.html', bol=bol, carriers=carriers, vendors=vendors,
                          available_jobs=available_jobs, bol_jobs=bol_jobs)


@app.route('/shipping/bol/<int:bol_id>/status', methods=['POST'])
@role_required('manager')
def bol_update_status(bol_id):
    """Update BoL status"""
    status = request.form.get('status')
    conn = get_db()
    
    if status == 'shipped':
        conn.execute('UPDATE bills_of_lading SET status = ?, ship_date = ? WHERE id = ?',
                    (status, request.form.get('ship_date'), bol_id))
    elif status == 'received':
        conn.execute('UPDATE bills_of_lading SET status = ?, received_date = ? WHERE id = ?',
                    (status, request.form.get('received_date'), bol_id))
    
    conn.commit()
    conn.close()
    flash(f'Status updated to {status}.', 'success')
    return redirect(url_for('bol_detail', bol_id=bol_id))


@app.route('/shipping/bol/<int:bol_id>/enter-stock', methods=['POST'])
@role_required('manager')
def bol_enter_stock(bol_id):
    """Mark BoL as entered into stock system"""
    conn = get_db()
    conn.execute('''
        UPDATE bills_of_lading SET entered_stock = 1, entered_stock_by = ?, entered_stock_date = ?
        WHERE id = ?
    ''', (session['user_name'], now_iso(), bol_id))
    conn.commit()
    conn.close()
    flash('Marked as entered into stock system.', 'success')
    return redirect(url_for('bol_detail', bol_id=bol_id))


# ============== Galvanizing Routes ==============

@app.route('/shipping/galv/ship/<int:job_id>', methods=['GET', 'POST'])
@role_required('manager')
def galv_ship(job_id):
    """Ship job to galvanizer"""
    conn = get_db()
    job = conn.execute('SELECT * FROM jobs WHERE id = ?', (job_id,)).fetchone()
    
    if not job:
        conn.close()
        flash('Job not found.', 'danger')
        return redirect(url_for('shipping_dashboard'))
    
    if request.method == 'POST':
        conn.execute('''
            INSERT INTO galvanizing (job_id, vendor_id, carrier_id, bol_number, status,
                shipped_date, expected_return, weight, notes, created_by, created_at)
            VALUES (?, ?, ?, ?, 'at_galv', ?, ?, ?, ?, ?, ?)
        ''', (
            job_id,
            request.form.get('vendor_id') or None,
            request.form.get('carrier_id') or None,
            request.form.get('bol_number') or None,
            request.form.get('ship_date'),
            request.form.get('expected_return'),
            request.form.get('weight') or None,
            request.form.get('notes') or None,
            session['user_name'],
            now_iso()
        ))
        conn.commit()
        conn.close()
        
        flash('Job shipped to galvanizer.', 'success')
        return redirect(url_for('shipping_dashboard'))
    
    galvanizers = conn.execute("SELECT * FROM vendors WHERE vendor_type = 'galvanizer' AND active = 1").fetchall()
    carriers = conn.execute('SELECT * FROM carriers WHERE active = 1 ORDER BY name').fetchall()
    conn.close()
    
    from datetime import datetime
    today = datetime.now().strftime('%Y-%m-%d')
    
    return render_template('galv_ship.html', job=job, galvanizers=galvanizers, carriers=carriers, today=today)


@app.route('/shipping/galv/receive/<int:galv_id>', methods=['GET', 'POST'])
@role_required('manager')
def galv_receive(galv_id):
    """Receive job back from galvanizer"""
    conn = get_db()
    
    galv = conn.execute('''
        SELECT g.*, j.number as job_number, j.addendum as job_addendum,
               v.name as vendor_name, c.name as carrier_name
        FROM galvanizing g
        JOIN jobs j ON g.job_id = j.id
        LEFT JOIN vendors v ON g.vendor_id = v.id
        LEFT JOIN carriers c ON g.carrier_id = c.id
        WHERE g.id = ?
    ''', (galv_id,)).fetchone()
    
    if not galv:
        conn.close()
        flash('Galvanizing record not found.', 'danger')
        return redirect(url_for('shipping_dashboard'))
    
    if request.method == 'POST':
        conn.execute('''
            UPDATE galvanizing SET status = 'received', received_date = ?, received_by = ?,
            condition = ?, notes = COALESCE(notes, '') || ?
            WHERE id = ?
        ''', (
            request.form.get('received_date'),
            request.form.get('received_by'),
            request.form.get('condition'),
            '\n' + request.form.get('notes', '') if request.form.get('notes') else '',
            galv_id
        ))
        
        # Update workcenter status
        conn.execute('''
            UPDATE job_workcenters SET status = 2, finish_timestamp = ?, finished_by = ?
            WHERE job_id = ? AND workcenter_name = 'Galvanizing'
        ''', (now_iso(), session['user_name'], galv['job_id']))
        
        conn.commit()
        conn.close()
        
        flash('Galvanizing received.', 'success')
        return redirect(url_for('shipping_dashboard'))
    
    conn.close()
    
    from datetime import datetime
    today = datetime.now().strftime('%Y-%m-%d')
    
    return render_template('galv_receive.html', galv=galv, today=today)


# ============== Carrier Routes ==============

@app.route('/shipping/carriers')
@role_required('manager')
def carrier_list():
    """List carriers and vendors"""
    conn = get_db()
    carriers = conn.execute('SELECT * FROM carriers WHERE active = 1 ORDER BY name').fetchall()
    vendors = conn.execute('SELECT * FROM vendors WHERE active = 1 ORDER BY vendor_type, name').fetchall()
    
    # Get addresses for vendors
    for i, v in enumerate(vendors):
        vendors[i] = dict(v)
        vendors[i]['addresses'] = conn.execute(
            'SELECT * FROM vendor_addresses WHERE vendor_id = ? ORDER BY is_default DESC', 
            (v['id'],)
        ).fetchall()
    
    conn.close()
    return render_template('carrier_list.html', carriers=carriers, vendors=vendors)


@app.route('/shipping/carrier/new', methods=['GET', 'POST'])
@role_required('manager')
def carrier_new():
    """Add new carrier"""
    if request.method == 'POST':
        conn = get_db()
        conn.execute('''
            INSERT INTO carriers (name, carrier_type, phone, email, address, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            request.form.get('name', '').strip(),
            request.form.get('carrier_type'),
            request.form.get('phone'),
            request.form.get('email'),
            request.form.get('address'),
            request.form.get('notes'),
            now_iso()
        ))
        conn.commit()
        conn.close()
        flash('Carrier added.', 'success')
        return redirect(url_for('carrier_list'))
    
    return render_template('carrier_form.html', carrier=None, contacts=[])


@app.route('/shipping/carrier/<int:carrier_id>/edit', methods=['GET', 'POST'])
@role_required('manager')
def carrier_edit(carrier_id):
    """Edit carrier"""
    conn = get_db()
    carrier = conn.execute('SELECT * FROM carriers WHERE id = ?', (carrier_id,)).fetchone()
    
    if not carrier:
        conn.close()
        flash('Carrier not found.', 'danger')
        return redirect(url_for('carrier_list'))
    
    if request.method == 'POST':
        conn.execute('''
            UPDATE carriers SET name = ?, carrier_type = ?, phone = ?, email = ?, address = ?, notes = ?
            WHERE id = ?
        ''', (
            request.form.get('name', '').strip(),
            request.form.get('carrier_type'),
            request.form.get('phone'),
            request.form.get('email'),
            request.form.get('address'),
            request.form.get('notes'),
            carrier_id
        ))
        conn.commit()
        conn.close()
        flash('Carrier updated.', 'success')
        return redirect(url_for('carrier_list'))
    
    contacts = conn.execute("SELECT * FROM contacts WHERE parent_type = 'carrier' AND parent_id = ?", (carrier_id,)).fetchall()
    conn.close()
    
    return render_template('carrier_form.html', carrier=carrier, contacts=contacts)


@app.route('/shipping/carrier/<int:carrier_id>/contacts')
@role_required('manager')
def carrier_contacts(carrier_id):
    return redirect(url_for('carrier_edit', carrier_id=carrier_id))


@app.route('/shipping/carrier/<int:carrier_id>/contact/new', methods=['GET', 'POST'])
@role_required('manager')
def carrier_contact_new(carrier_id):
    """Add contact for carrier"""
    conn = get_db()
    carrier = conn.execute('SELECT * FROM carriers WHERE id = ?', (carrier_id,)).fetchone()
    
    if request.method == 'POST':
        conn.execute('''
            INSERT INTO contacts (parent_type, parent_id, name, title, phone, cell, email, fax, is_primary, notes, created_at)
            VALUES ('carrier', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            carrier_id,
            request.form.get('name'),
            request.form.get('title'),
            request.form.get('phone'),
            request.form.get('cell'),
            request.form.get('email'),
            request.form.get('fax'),
            1 if request.form.get('is_primary') else 0,
            request.form.get('notes'),
            now_iso()
        ))
        conn.commit()
        conn.close()
        flash('Contact added.', 'success')
        return redirect(url_for('carrier_edit', carrier_id=carrier_id))
    
    conn.close()
    return render_template('contact_form.html', contact=None, parent_type='carrier', 
                          parent_name=carrier['name'], back_url=url_for('carrier_edit', carrier_id=carrier_id))


# ============== Vendor Routes ==============

@app.route('/shipping/vendor/new', methods=['GET', 'POST'])
@role_required('manager')
def vendor_new():
    """Add new vendor"""
    if request.method == 'POST':
        conn = get_db()
        conn.execute('''
            INSERT INTO vendors (name, vendor_type, phone, email, website, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            request.form.get('name', '').strip(),
            request.form.get('vendor_type'),
            request.form.get('phone'),
            request.form.get('email'),
            request.form.get('website'),
            request.form.get('notes'),
            now_iso()
        ))
        conn.commit()
        conn.close()
        flash('Vendor added.', 'success')
        return redirect(url_for('carrier_list'))
    
    return render_template('vendor_form.html', vendor=None, addresses=[], contacts=[])


@app.route('/shipping/vendor/<int:vendor_id>/edit', methods=['GET', 'POST'])
@role_required('manager')
def vendor_edit(vendor_id):
    """Edit vendor"""
    conn = get_db()
    vendor = conn.execute('SELECT * FROM vendors WHERE id = ?', (vendor_id,)).fetchone()
    
    if not vendor:
        conn.close()
        flash('Vendor not found.', 'danger')
        return redirect(url_for('carrier_list'))
    
    if request.method == 'POST':
        conn.execute('''
            UPDATE vendors SET name = ?, vendor_type = ?, phone = ?, email = ?, website = ?, notes = ?
            WHERE id = ?
        ''', (
            request.form.get('name', '').strip(),
            request.form.get('vendor_type'),
            request.form.get('phone'),
            request.form.get('email'),
            request.form.get('website'),
            request.form.get('notes'),
            vendor_id
        ))
        conn.commit()
        conn.close()
        flash('Vendor updated.', 'success')
        return redirect(url_for('carrier_list'))
    
    addresses = conn.execute('SELECT * FROM vendor_addresses WHERE vendor_id = ? ORDER BY is_default DESC', (vendor_id,)).fetchall()
    contacts = conn.execute("SELECT * FROM contacts WHERE parent_type = 'vendor' AND parent_id = ?", (vendor_id,)).fetchall()
    conn.close()
    
    return render_template('vendor_form.html', vendor=vendor, addresses=addresses, contacts=contacts)


@app.route('/shipping/vendor/<int:vendor_id>/contacts')
@role_required('manager')
def vendor_contacts(vendor_id):
    return redirect(url_for('vendor_edit', vendor_id=vendor_id))


@app.route('/shipping/vendor/<int:vendor_id>/address/new', methods=['GET', 'POST'])
@role_required('manager')
def vendor_address_new(vendor_id):
    """Add address for vendor"""
    conn = get_db()
    vendor = conn.execute('SELECT * FROM vendors WHERE id = ?', (vendor_id,)).fetchone()
    
    if request.method == 'POST':
        conn.execute('''
            INSERT INTO vendor_addresses (vendor_id, address_name, street, city, state, zip, is_default)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            vendor_id,
            request.form.get('address_name'),
            request.form.get('street'),
            request.form.get('city'),
            request.form.get('state'),
            request.form.get('zip'),
            1 if request.form.get('is_default') else 0
        ))
        conn.commit()
        conn.close()
        flash('Address added.', 'success')
        return redirect(url_for('vendor_edit', vendor_id=vendor_id))
    
    conn.close()
    return render_template('address_form.html', address=None, vendor_name=vendor['name'],
                          back_url=url_for('vendor_edit', vendor_id=vendor_id))


@app.route('/shipping/vendor/address/<int:address_id>/edit', methods=['GET', 'POST'])
@role_required('manager')
def vendor_address_edit(address_id):
    """Edit vendor address"""
    conn = get_db()
    address = conn.execute('SELECT * FROM vendor_addresses WHERE id = ?', (address_id,)).fetchone()
    vendor = conn.execute('SELECT * FROM vendors WHERE id = ?', (address['vendor_id'],)).fetchone()
    
    if request.method == 'POST':
        conn.execute('''
            UPDATE vendor_addresses SET address_name = ?, street = ?, city = ?, state = ?, zip = ?, is_default = ?
            WHERE id = ?
        ''', (
            request.form.get('address_name'),
            request.form.get('street'),
            request.form.get('city'),
            request.form.get('state'),
            request.form.get('zip'),
            1 if request.form.get('is_default') else 0,
            address_id
        ))
        conn.commit()
        conn.close()
        flash('Address updated.', 'success')
        return redirect(url_for('vendor_edit', vendor_id=address['vendor_id']))
    
    conn.close()
    return render_template('address_form.html', address=address, vendor_name=vendor['name'],
                          back_url=url_for('vendor_edit', vendor_id=address['vendor_id']))


@app.route('/shipping/vendor/address/<int:address_id>/default', methods=['POST'])
@role_required('manager')
def vendor_address_default(address_id):
    """Set address as default"""
    conn = get_db()
    address = conn.execute('SELECT vendor_id FROM vendor_addresses WHERE id = ?', (address_id,)).fetchone()
    conn.execute('UPDATE vendor_addresses SET is_default = 0 WHERE vendor_id = ?', (address['vendor_id'],))
    conn.execute('UPDATE vendor_addresses SET is_default = 1 WHERE id = ?', (address_id,))
    conn.commit()
    conn.close()
    flash('Default address updated.', 'success')
    return redirect(url_for('vendor_edit', vendor_id=address['vendor_id']))


@app.route('/shipping/vendor/<int:vendor_id>/contact/new', methods=['GET', 'POST'])
@role_required('manager')
def vendor_contact_new(vendor_id):
    """Add contact for vendor"""
    conn = get_db()
    vendor = conn.execute('SELECT * FROM vendors WHERE id = ?', (vendor_id,)).fetchone()
    
    if request.method == 'POST':
        conn.execute('''
            INSERT INTO contacts (parent_type, parent_id, name, title, phone, cell, email, fax, is_primary, notes, created_at)
            VALUES ('vendor', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            vendor_id,
            request.form.get('name'),
            request.form.get('title'),
            request.form.get('phone'),
            request.form.get('cell'),
            request.form.get('email'),
            request.form.get('fax'),
            1 if request.form.get('is_primary') else 0,
            request.form.get('notes'),
            now_iso()
        ))
        conn.commit()
        conn.close()
        flash('Contact added.', 'success')
        return redirect(url_for('vendor_edit', vendor_id=vendor_id))
    
    conn.close()
    return render_template('contact_form.html', contact=None, parent_type='vendor',
                          parent_name=vendor['name'], back_url=url_for('vendor_edit', vendor_id=vendor_id))


# ============== Heat Number Routes ==============

@app.route('/shipping/heat-numbers')
@role_required('manager')
def heat_number_list():
    """List heat numbers"""
    search_query = request.args.get('q', '')
    filter_type = request.args.get('filter', '')
    
    conn = get_db()
    
    query = '''
        SELECT h.*, j.number as job_number, j.addendum as job_addendum, b.bol_number
        FROM heat_numbers h
        LEFT JOIN jobs j ON h.job_id = j.id
        LEFT JOIN bills_of_lading b ON h.bol_id = b.id
        WHERE 1=1
    '''
    params = []
    
    if search_query:
        query += ' AND (h.heat_number LIKE ? OR h.material_description LIKE ? OR j.number LIKE ?)'
        params.extend([f'%{search_query}%', f'%{search_query}%', f'%{search_query}%'])
    
    if filter_type == 'missing_cert':
        query += ' AND h.mill_cert_path IS NULL'
    elif filter_type == 'recent':
        query += ' ORDER BY h.updated_at DESC'
    else:
        query += ' ORDER BY h.created_at DESC'
    
    heat_numbers = conn.execute(query, params).fetchall()
    conn.close()
    
    return render_template('heat_number_list.html', heat_numbers=heat_numbers, 
                          search_query=search_query, filter=filter_type)


@app.route('/shipping/heat-number/new', methods=['GET', 'POST'])
@role_required('manager')
def heat_number_new():
    """Add new heat number"""
    conn = get_db()
    preselect_bol = request.args.get('bol_id')
    
    if request.method == 'POST':
        conn.execute('''
            INSERT INTO heat_numbers (heat_number, material_description, job_id, bol_id, vendor_id,
                weight, country_of_origin, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            request.form.get('heat_number', '').strip(),
            request.form.get('material_description'),
            request.form.get('job_id') or None,
            request.form.get('bol_id') or None,
            request.form.get('vendor_id') or None,
            request.form.get('weight') or None,
            request.form.get('country_of_origin', 'USA'),
            session['user_name'],
            now_iso()
        ))
        heat_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
        
        # Handle mill cert upload
        if 'mill_cert' in request.files:
            file = request.files['mill_cert']
            if file and file.filename:
                from werkzeug.utils import secure_filename
                filename = secure_filename(f"millcert_{heat_id}_{file.filename}")
                file.save(os.path.join(Config.UPLOAD_FOLDER, filename))
                conn.execute('UPDATE heat_numbers SET mill_cert_path = ? WHERE id = ?', (filename, heat_id))
        
        conn.commit()
        conn.close()
        flash('Heat number added.', 'success')
        return redirect(url_for('heat_number_list'))
    
    jobs = conn.execute('SELECT * FROM jobs WHERE archived = 0 ORDER BY number').fetchall()
    bols = conn.execute('SELECT * FROM bills_of_lading ORDER BY created_at DESC LIMIT 50').fetchall()
    vendors = conn.execute("SELECT * FROM vendors WHERE active = 1 AND vendor_type = 'material_supplier' ORDER BY name").fetchall()
    conn.close()
    
    return render_template('heat_number_form.html', heat=None, jobs=jobs, bols=bols, vendors=vendors, preselect_bol=preselect_bol)


@app.route('/shipping/heat-number/<int:heat_id>/edit', methods=['GET', 'POST'])
@role_required('manager')
def heat_number_edit(heat_id):
    """Edit heat number with change tracking"""
    conn = get_db()
    heat = conn.execute('SELECT * FROM heat_numbers WHERE id = ?', (heat_id,)).fetchone()
    
    if not heat:
        conn.close()
        flash('Heat number not found.', 'danger')
        return redirect(url_for('heat_number_list'))
    
    if request.method == 'POST':
        # Log the change
        conn.execute('''
            INSERT INTO heat_number_history (heat_number_id, old_heat_number, new_heat_number,
                old_job_id, new_job_id, old_mill_cert, new_mill_cert, change_reason, change_notes,
                changed_by, changed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            heat_id,
            heat['heat_number'],
            request.form.get('heat_number', '').strip(),
            heat['job_id'],
            request.form.get('job_id') or None,
            heat['mill_cert_path'],
            heat['mill_cert_path'],  # Will update below if changed
            request.form.get('change_reason'),
            request.form.get('change_notes'),
            session['user_name'],
            now_iso()
        ))
        
        # Handle mill cert
        new_cert_path = heat['mill_cert_path']
        if request.form.get('remove_cert'):
            new_cert_path = None
        elif 'mill_cert' in request.files:
            file = request.files['mill_cert']
            if file and file.filename:
                from werkzeug.utils import secure_filename
                filename = secure_filename(f"millcert_{heat_id}_{file.filename}")
                file.save(os.path.join(Config.UPLOAD_FOLDER, filename))
                new_cert_path = filename
        
        # Update history with actual new cert
        conn.execute('UPDATE heat_number_history SET new_mill_cert = ? WHERE heat_number_id = ? ORDER BY id DESC LIMIT 1', (new_cert_path, heat_id))
        
        # Update the heat number
        conn.execute('''
            UPDATE heat_numbers SET heat_number = ?, material_description = ?, job_id = ?, bol_id = ?,
                vendor_id = ?, weight = ?, country_of_origin = ?, mill_cert_path = ?, updated_at = ?
            WHERE id = ?
        ''', (
            request.form.get('heat_number', '').strip(),
            request.form.get('material_description'),
            request.form.get('job_id') or None,
            request.form.get('bol_id') or None,
            request.form.get('vendor_id') or None,
            request.form.get('weight') or None,
            request.form.get('country_of_origin', 'USA'),
            new_cert_path,
            now_iso(),
            heat_id
        ))
        
        conn.commit()
        conn.close()
        flash('Heat number updated.', 'success')
        return redirect(url_for('heat_number_list'))
    
    jobs = conn.execute('SELECT * FROM jobs WHERE archived = 0 ORDER BY number').fetchall()
    bols = conn.execute('SELECT * FROM bills_of_lading ORDER BY created_at DESC LIMIT 50').fetchall()
    vendors = conn.execute("SELECT * FROM vendors WHERE active = 1 AND vendor_type = 'material_supplier' ORDER BY name").fetchall()
    conn.close()
    
    return render_template('heat_number_form.html', heat=heat, jobs=jobs, bols=bols, vendors=vendors, preselect_bol=None)


@app.route('/shipping/heat-number/<int:heat_id>/history')
@role_required('manager')
def heat_number_history(heat_id):
    """View heat number change history"""
    conn = get_db()
    heat = conn.execute('SELECT * FROM heat_numbers WHERE id = ?', (heat_id,)).fetchone()
    
    if not heat:
        conn.close()
        flash('Heat number not found.', 'danger')
        return redirect(url_for('heat_number_list'))
    
    history = conn.execute('''
        SELECT h.*, 
               oj.number || oj.addendum as old_job_number,
               nj.number || nj.addendum as new_job_number
        FROM heat_number_history h
        LEFT JOIN jobs oj ON h.old_job_id = oj.id
        LEFT JOIN jobs nj ON h.new_job_id = nj.id
        WHERE h.heat_number_id = ?
        ORDER BY h.changed_at DESC
    ''', (heat_id,)).fetchall()
    
    job = conn.execute('SELECT * FROM jobs WHERE id = ?', (heat['job_id'],)).fetchone() if heat['job_id'] else None
    bol = conn.execute('SELECT * FROM bills_of_lading WHERE id = ?', (heat['bol_id'],)).fetchone() if heat['bol_id'] else None
    
    conn.close()
    
    return render_template('heat_number_history.html', heat=heat, history=history, job=job, bol=bol)


@app.route('/shipping/bol/<int:bol_id>/heat-numbers')
@role_required('manager')
def bol_heat_numbers(bol_id):
    """Manage heat numbers for a BoL"""
    return redirect(url_for('heat_number_new', bol_id=bol_id))


# ============== File Management Routes ==============

@app.route('/files/upload', methods=['GET', 'POST'])
@login_required
def file_upload():
    """Upload a file - supports both form submission and AJAX drag-and-drop"""
    job_id = request.args.get('job_id') or request.form.get('job_id')
    workcenter_name = request.args.get('workcenter') or request.form.get('workcenter_name')
    note_id = request.args.get('note_id') or request.form.get('note_id')
    bol_id = request.args.get('bol_id') or request.form.get('bol_id')
    preselect_category = request.args.get('category', '')
    preselect_workcenter = request.args.get('target_workcenter', '')
    
    # Check if this is an AJAX request
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.accept_mimetypes.best == 'application/json'
    
    # Determine back URL
    if job_id:
        back_url = url_for('job_files', job_id=job_id)
    elif bol_id:
        back_url = url_for('bol_detail', bol_id=bol_id)
    else:
        back_url = url_for('home')
    
    if request.method == 'POST':
        if 'file' not in request.files:
            if is_ajax:
                return jsonify({'success': False, 'error': 'No file selected'}), 400
            flash('No file selected.', 'danger')
            return redirect(request.url)
        
        file = request.files['file']
        if file.filename == '':
            if is_ajax:
                return jsonify({'success': False, 'error': 'No file selected'}), 400
            flash('No file selected.', 'danger')
            return redirect(request.url)
        
        if not allowed_file(file.filename):
            if is_ajax:
                return jsonify({'success': False, 'error': 'File type not allowed'}), 400
            flash('File type not allowed.', 'danger')
            return redirect(request.url)
        
        # Generate unique filename
        original_filename = file.filename
        file_ext = original_filename.rsplit('.', 1)[1].lower()
        timestamp = now_iso().replace(' ', '_').replace(':', '-')
        safe_name = secure_filename(original_filename.rsplit('.', 1)[0])
        new_filename = f"{timestamp}_{safe_name}.{file_ext}"
        
        # Save file
        file_path = os.path.join(Config.UPLOAD_FOLDER, new_filename)
        file.save(file_path)
        file_size = os.path.getsize(file_path)
        
        # Get form data
        category = request.form.get('category', 'other')
        target_workcenter = request.form.get('target_workcenter', '')
        description = request.form.get('description', '')
        photo_stage = request.form.get('photo_stage', '') if category == 'photo' else None
        
        # Insert into database
        conn = get_db()
        conn.execute('''
            INSERT INTO file_attachments (filename, original_filename, file_type, file_size, 
                category, photo_stage, job_id, workcenter_name, target_workcenter, note_id, bol_id,
                description, uploaded_by, uploaded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            new_filename,
            original_filename,
            file_ext,
            file_size,
            category,
            photo_stage,
            job_id or None,
            workcenter_name or None,
            target_workcenter or None,
            note_id or None,
            bol_id or None,
            description,
            session['user_name'],
            now_iso()
        ))
        
        conn.commit()
        conn.close()
        
        # Log audit if job attached (after closing connection to avoid lock)
        if job_id:
            log_audit(job_id, 'File Uploaded', f'Uploaded file: {original_filename}', 
                     session.get('user_id'), session['user_name'])
        
        # Return JSON for AJAX requests
        if is_ajax:
            return jsonify({'success': True, 'filename': original_filename})
        
        flash(f'File "{original_filename}" uploaded successfully.', 'success')
        return redirect(back_url)
    
    # GET request - show upload form
    show_photo_stage = preselect_category == 'photo'
    
    return render_template('file_upload.html',
                          categories=FILE_CATEGORIES,
                          workcenters=WORKCENTERS,
                          photo_stages=PHOTO_STAGES,
                          job_id=job_id,
                          workcenter_name=workcenter_name,
                          note_id=note_id,
                          bol_id=bol_id,
                          preselect_category=preselect_category,
                          preselect_workcenter=preselect_workcenter,
                          show_photo_stage=show_photo_stage,
                          back_url=back_url)


@app.route('/job/<int:job_id>/files')
@login_required
def job_files(job_id):
    """View all files for a job"""
    conn = get_db()
    job = conn.execute('SELECT * FROM jobs WHERE id = ?', (job_id,)).fetchone()
    
    if not job:
        conn.close()
        flash('Job not found.', 'danger')
        return redirect(url_for('job_list'))
    
    category_filter = request.args.get('category', '')
    highlight_workcenter = request.args.get('highlight', '')
    
    query = 'SELECT * FROM file_attachments WHERE job_id = ?'
    params = [job_id]
    
    if category_filter:
        query += ' AND category = ?'
        params.append(category_filter)
    
    query += ' ORDER BY uploaded_at DESC'
    
    files = conn.execute(query, params).fetchall()
    conn.close()
    
    # Add category names to files
    files_with_names = []
    for f in files:
        f_dict = dict(f)
        f_dict['category_name'] = get_file_category_name(f['category'])
        files_with_names.append(f_dict)
    
    return render_template('file_list.html',
                          job=job,
                          files=files_with_names,
                          categories=FILE_CATEGORIES,
                          category_filter=category_filter,
                          highlight_workcenter=highlight_workcenter)


@app.route('/files/<int:file_id>/edit', methods=['GET', 'POST'])
@login_required
def file_edit(file_id):
    """Edit file metadata (category, description, target workcenter)"""
    conn = get_db()
    file = conn.execute('SELECT * FROM file_attachments WHERE id = ?', (file_id,)).fetchone()
    
    if not file:
        conn.close()
        flash('File not found.', 'danger')
        return redirect(url_for('home'))
    
    # Determine redirect URL
    if file['job_id']:
        back_url = url_for('job_detail', job_id=file['job_id'])
    elif file['bol_id']:
        back_url = url_for('bol_detail', bol_id=file['bol_id'])
    else:
        back_url = url_for('home')
    
    if request.method == 'POST':
        category = request.form.get('category', 'other')
        target_workcenter = request.form.get('target_workcenter', '')
        description = request.form.get('description', '')
        photo_stage = request.form.get('photo_stage', '') if category == 'photo' else None
        
        conn.execute('''
            UPDATE file_attachments 
            SET category = ?, target_workcenter = ?, description = ?, photo_stage = ?
            WHERE id = ?
        ''', (category, target_workcenter, description, photo_stage, file_id))
        
        conn.commit()
        conn.close()
        
        # Log audit if job attached
        if file['job_id']:
            log_audit(file['job_id'], 'File Updated', f'Updated file metadata: {file["original_filename"]}', 
                     session.get('user_id'), session['user_name'])
        
        flash(f'File "{file["original_filename"]}" updated.', 'success')
        return redirect(back_url)
    
    conn.close()
    
    return render_template('file_edit.html',
                          file=file,
                          categories=FILE_CATEGORIES,
                          workcenters=WORKCENTERS,
                          photo_stages=PHOTO_STAGES,
                          back_url=back_url)


@app.route('/files/<int:file_id>/delete', methods=['POST'])
@role_required('foreman')
def file_delete(file_id):
    """Delete a file"""
    conn = get_db()
    file = conn.execute('SELECT * FROM file_attachments WHERE id = ?', (file_id,)).fetchone()
    
    if not file:
        conn.close()
        flash('File not found.', 'danger')
        return redirect(url_for('home'))
    
    # Delete physical file
    try:
        file_path = os.path.join(Config.UPLOAD_FOLDER, file['filename'])
        if os.path.exists(file_path):
            os.remove(file_path)
    except Exception as e:
        print(f"Error deleting file: {e}")
    
    # Delete database record
    conn.execute('DELETE FROM file_attachments WHERE id = ?', (file_id,))
    
    # Log if job attached
    if file['job_id']:
        log_audit(file['job_id'], f"Deleted file: {file['original_filename']}", session['user_name'])
    
    conn.commit()
    conn.close()
    
    flash('File deleted.', 'success')
    
    # Redirect back
    redirect_url = request.form.get('redirect', url_for('home'))
    return redirect(redirect_url)


@app.route('/workcenter/<workcenter>/files')
@login_required
def workcenter_files(workcenter):
    """View files targeted to a specific workcenter"""
    workcenter_name = workcenter.replace('_', ' ')
    
    conn = get_db()
    
    # Get files targeted to this workcenter, with job info
    files = conn.execute('''
        SELECT f.*, j.number as job_number, j.addendum as job_addendum, j.description as job_description
        FROM file_attachments f
        LEFT JOIN jobs j ON f.job_id = j.id
        WHERE f.target_workcenter = ?
        AND (j.archived = 0 OR j.archived IS NULL)
        ORDER BY f.uploaded_at DESC
    ''', (workcenter_name,)).fetchall()
    
    conn.close()
    
    # Add category names
    files_with_names = []
    for f in files:
        f_dict = dict(f)
        f_dict['category_name'] = get_file_category_name(f['category'])
        files_with_names.append(f_dict)
    
    return render_template('workcenter_files.html',
                          workcenter=workcenter_name,
                          files=files_with_names,
                          categories=FILE_CATEGORIES)


@app.route('/api/job/<int:job_id>/files')
@login_required
def api_job_files(job_id):
    """API endpoint to get files for a job"""
    conn = get_db()
    files = conn.execute('''
        SELECT id, filename, original_filename, file_type, category, target_workcenter, 
               description, uploaded_by, uploaded_at
        FROM file_attachments 
        WHERE job_id = ?
        ORDER BY uploaded_at DESC
    ''', (job_id,)).fetchall()
    conn.close()
    
    return jsonify([dict(f) for f in files])


# ============== QC Photo Documentation Routes ==============

@app.route('/qc/photos')
@login_required
def qc_photos():
    """QC Photo Documentation Gallery"""
    job_filter = request.args.get('job_id', type=int)
    stage_filter = request.args.get('stage', '')
    
    conn = get_db()
    
    # Get all photos (category = 'photo')
    query = '''
        SELECT f.*, j.number as job_number, j.addendum as job_addendum, j.description as job_description
        FROM file_attachments f
        JOIN jobs j ON f.job_id = j.id
        WHERE f.category = 'photo' AND j.archived = 0
    '''
    params = []
    
    if job_filter:
        query += ' AND f.job_id = ?'
        params.append(job_filter)
    
    if stage_filter:
        query += ' AND f.photo_stage = ?'
        params.append(stage_filter)
    
    query += ' ORDER BY f.uploaded_at DESC'
    
    photos = conn.execute(query, params).fetchall()
    
    # Get stage counts
    stage_counts = {}
    for stage in PHOTO_STAGES:
        count_query = '''
            SELECT COUNT(*) FROM file_attachments f
            JOIN jobs j ON f.job_id = j.id
            WHERE f.category = 'photo' AND f.photo_stage = ? AND j.archived = 0
        '''
        count_params = [stage]
        if job_filter:
            count_query += ' AND f.job_id = ?'
            count_params.append(job_filter)
        stage_counts[stage] = conn.execute(count_query, count_params).fetchone()[0]
    
    # Get jobs for filter dropdown
    jobs = conn.execute('''
        SELECT DISTINCT j.id, j.number, j.addendum, j.description
        FROM jobs j
        JOIN file_attachments f ON j.id = f.job_id
        WHERE f.category = 'photo' AND j.archived = 0
        ORDER BY j.number DESC
    ''').fetchall()
    
    conn.close()
    
    return render_template('qc_photos.html',
                          photos=photos,
                          jobs=jobs,
                          stage_counts=stage_counts,
                          job_filter=job_filter,
                          stage_filter=stage_filter)


@app.route('/qc/photos/upload', methods=['GET', 'POST'])
@login_required
def qc_photo_upload():
    """Upload a QC documentation photo"""
    preselect_job = request.args.get('job_id', type=int)
    
    if request.method == 'POST':
        job_id = request.form.get('job_id')
        photo_stage = request.form.get('photo_stage')
        description = request.form.get('description', '').strip()
        
        if not job_id:
            flash('Please select a job.', 'danger')
            return redirect(request.url)
        
        file = request.files.get('file')
        if not file or file.filename == '':
            flash('Please select a photo.', 'danger')
            return redirect(request.url)
        
        if not allowed_file(file.filename):
            flash('Invalid file type. Please upload an image.', 'danger')
            return redirect(request.url)
        
        # Check it's actually an image
        file_ext = file.filename.rsplit('.', 1)[1].lower()
        if file_ext not in ['jpg', 'jpeg', 'png', 'gif']:
            flash('Please upload an image file (JPG, PNG, GIF).', 'danger')
            return redirect(request.url)
        
        # Generate unique filename
        original_filename = file.filename
        timestamp = now_iso().replace(' ', '_').replace(':', '-')
        safe_name = secure_filename(original_filename.rsplit('.', 1)[0])
        new_filename = f"qc_{timestamp}_{safe_name}.{file_ext}"
        
        # Save file
        file_path = os.path.join(Config.UPLOAD_FOLDER, new_filename)
        file.save(file_path)
        file_size = os.path.getsize(file_path)
        
        # Insert into database
        conn = get_db()
        conn.execute('''
            INSERT INTO file_attachments (filename, original_filename, file_type, file_size, 
                category, photo_stage, job_id, target_workcenter, description, uploaded_by, uploaded_at)
            VALUES (?, ?, ?, ?, 'photo', ?, ?, 'Quality Control', ?, ?, ?)
        ''', (
            new_filename,
            original_filename,
            file_ext,
            file_size,
            photo_stage,
            job_id,
            description,
            session['user_name'],
            now_iso()
        ))
        
        log_audit(job_id, f"QC Photo uploaded: {photo_stage}", session['user_name'])
        conn.commit()
        conn.close()
        
        flash(f'QC photo uploaded successfully ({photo_stage}).', 'success')
        return redirect(url_for('qc_photos'))
    
    # GET - show upload form
    conn = get_db()
    jobs = conn.execute('''
        SELECT id, number, addendum, description FROM jobs 
        WHERE archived = 0 AND is_draft = 0
        ORDER BY priority DESC, current_ship_date ASC
    ''').fetchall()
    conn.close()
    
    return render_template('qc_photo_upload.html', 
                          jobs=jobs, 
                          preselect_job=preselect_job)


@app.route('/job/<int:job_id>/qc-photos')
@login_required
def job_qc_photos(job_id):
    """View QC photos for a specific job"""
    return redirect(url_for('qc_photos', job_id=job_id))


# ============== Purchasing Routes ==============

@app.route('/purchasing')
@login_required
def purchasing_dashboard():
    """Purchasing dashboard with PO list and stats"""
    status_filter = request.args.get('status', '')
    job_filter = request.args.get('job_id', type=int)
    search_query = request.args.get('search', '')
    
    conn = get_db()
    
    # Build query
    query = '''
        SELECT po.*, j.number as job_number, j.addendum as job_addendum,
               (SELECT COUNT(*) FROM po_line_items WHERE po_id = po.id) as item_count,
               (SELECT COUNT(*) FROM po_line_items WHERE po_id = po.id AND quantity_received >= quantity_ordered) as items_received
        FROM purchase_orders po
        LEFT JOIN jobs j ON po.job_id = j.id
        WHERE 1=1
    '''
    params = []
    
    if status_filter:
        query += ' AND po.status = ?'
        params.append(status_filter)
    
    if job_filter:
        query += ' AND po.job_id = ?'
        params.append(job_filter)
    
    if search_query:
        query += ' AND (po.po_number LIKE ? OR po.vendor_name LIKE ?)'
        params.extend([f'%{search_query}%', f'%{search_query}%'])
    
    query += ' ORDER BY po.created_at DESC'
    
    purchase_orders = conn.execute(query, params).fetchall()
    
    # Check for overdue POs
    from datetime import datetime
    today = datetime.now().strftime('%Y-%m-%d')
    pos_with_overdue = []
    for po in purchase_orders:
        po_dict = dict(po)
        po_dict['is_overdue'] = po['expected_date'] and po['expected_date'] < today and po['status'] not in ['received', 'cancelled']
        pos_with_overdue.append(po_dict)
    
    # Stats
    stats = {
        'draft': conn.execute("SELECT COUNT(*) FROM purchase_orders WHERE status = 'draft'").fetchone()[0],
        'submitted': conn.execute("SELECT COUNT(*) FROM purchase_orders WHERE status IN ('submitted', 'confirmed')").fetchone()[0],
        'partial': conn.execute("SELECT COUNT(*) FROM purchase_orders WHERE status = 'partial'").fetchone()[0],
        'received': conn.execute('''
            SELECT COUNT(*) FROM purchase_orders 
            WHERE status = 'received' AND created_at > date('now', '-30 days')
        ''').fetchone()[0]
    }
    
    # Outstanding items
    outstanding_items = conn.execute('''
        SELECT li.*, po.po_number, po.job_id, j.number as job_number, j.addendum as job_addendum
        FROM po_line_items li
        JOIN purchase_orders po ON li.po_id = po.id
        LEFT JOIN jobs j ON po.job_id = j.id
        WHERE li.quantity_received < li.quantity_ordered
        AND po.status NOT IN ('draft', 'cancelled')
        ORDER BY po.expected_date ASC
        LIMIT 20
    ''').fetchall()
    
    # Jobs for filter
    jobs = conn.execute('''
        SELECT DISTINCT j.id, j.number, j.addendum 
        FROM jobs j
        JOIN purchase_orders po ON j.id = po.job_id
        ORDER BY j.number DESC
    ''').fetchall()
    
    conn.close()
    
    return render_template('purchasing_dashboard.html',
                          purchase_orders=pos_with_overdue,
                          stats=stats,
                          outstanding_items=outstanding_items,
                          jobs=jobs,
                          status_filter=status_filter,
                          job_filter=job_filter,
                          search_query=search_query)


@app.route('/purchasing/po/new', methods=['GET', 'POST'])
@login_required
def po_new():
    """Create new purchase order"""
    preselect_job = request.args.get('job_id', type=int)
    
    if request.method == 'POST':
        po_number = request.form.get('po_number', '').strip()
        job_id = request.form.get('job_id') or None
        vendor_id = request.form.get('vendor_id') or None
        vendor_name = request.form.get('vendor_name', '').strip()
        order_date = request.form.get('order_date', '')
        expected_date = request.form.get('expected_date', '')
        notes = request.form.get('notes', '').strip()
        action = request.form.get('action', 'save')
        
        if not po_number:
            flash('PO number is required.', 'danger')
            return redirect(request.url)
        
        conn = get_db()
        
        # Check for duplicate PO number
        existing = conn.execute('SELECT id FROM purchase_orders WHERE po_number = ?', (po_number,)).fetchone()
        if existing:
            conn.close()
            flash('PO number already exists.', 'danger')
            return redirect(request.url)
        
        # Determine status
        status = 'submitted' if action == 'submit' else 'draft'
        
        # Insert PO
        cursor = conn.execute('''
            INSERT INTO purchase_orders (po_number, job_id, vendor_id, vendor_name, status, 
                order_date, expected_date, notes, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (po_number, job_id, vendor_id, vendor_name, status, order_date, expected_date, 
              notes, session['user_name'], now_iso()))
        po_id = cursor.lastrowid
        
        # Insert line items
        item_ids = request.form.getlist('item_id[]')
        categories = request.form.getlist('item_category[]')
        descriptions = request.form.getlist('item_description[]')
        quantities = request.form.getlist('item_qty[]')
        units = request.form.getlist('item_unit[]')
        prices = request.form.getlist('item_price[]')
        heats = request.form.getlist('item_heat[]')
        
        for i, desc in enumerate(descriptions):
            if desc.strip():
                conn.execute('''
                    INSERT INTO po_line_items (po_id, item_number, category, description, 
                        quantity_ordered, unit, unit_price, heat_number, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending')
                ''', (
                    po_id, i + 1, 
                    categories[i] if i < len(categories) else 'misc',
                    desc.strip(),
                    float(quantities[i]) if i < len(quantities) and quantities[i] else 0,
                    units[i] if i < len(units) else 'ea',
                    float(prices[i]) if i < len(prices) and prices[i] else 0,
                    heats[i] if i < len(heats) else None
                ))
        
        # Log audit
        if job_id:
            log_audit(job_id, f'PO Created: {po_number}', f'Purchase order created', 
                     session['user_id'], session['user_name'])
        
        conn.commit()
        conn.close()
        
        flash(f'PO {po_number} created successfully.', 'success')
        return redirect(url_for('po_detail', po_id=po_id))
    
    # GET - show form
    conn = get_db()
    jobs = conn.execute('''
        SELECT id, number, addendum, description FROM jobs 
        WHERE archived = 0 AND is_draft = 0
        ORDER BY priority DESC, number DESC
    ''').fetchall()
    vendors = conn.execute('SELECT id, name FROM vendors ORDER BY name').fetchall()
    
    # Generate next PO number
    last_po = conn.execute('''
        SELECT po_number FROM purchase_orders 
        WHERE po_number LIKE 'PO-%' 
        ORDER BY id DESC LIMIT 1
    ''').fetchone()
    
    if last_po:
        try:
            last_num = int(last_po['po_number'].split('-')[-1])
            next_po_number = f"PO-{last_num + 1:04d}"
        except:
            next_po_number = f"PO-{now_iso()[:10]}-001"
    else:
        next_po_number = "PO-0001"
    
    conn.close()
    
    return render_template('po_form.html',
                          po=None,
                          line_items=None,
                          jobs=jobs,
                          vendors=vendors,
                          preselect_job=preselect_job,
                          next_po_number=next_po_number,
                          today=now_iso()[:10])


@app.route('/purchasing/po/<int:po_id>')
@login_required
def po_detail(po_id):
    """View purchase order details"""
    conn = get_db()
    
    po = conn.execute('SELECT * FROM purchase_orders WHERE id = ?', (po_id,)).fetchone()
    if not po:
        conn.close()
        flash('Purchase order not found.', 'danger')
        return redirect(url_for('purchasing_dashboard'))
    
    job = None
    if po['job_id']:
        job = conn.execute('SELECT * FROM jobs WHERE id = ?', (po['job_id'],)).fetchone()
    
    line_items = conn.execute('''
        SELECT * FROM po_line_items WHERE po_id = ? ORDER BY item_number
    ''', (po_id,)).fetchall()
    
    receipts = conn.execute('''
        SELECT r.*, li.description as item_description
        FROM po_receipts r
        LEFT JOIN po_line_items li ON r.line_item_id = li.id
        WHERE r.po_id = ?
        ORDER BY r.created_at DESC
    ''', (po_id,)).fetchall()
    
    conn.close()
    
    # Calculate totals
    total_value = sum(item['quantity_ordered'] * item['unit_price'] for item in line_items)
    items_fully_received = sum(1 for item in line_items if item['quantity_received'] >= item['quantity_ordered'])
    
    # Check if overdue
    from datetime import datetime
    today = datetime.now().strftime('%Y-%m-%d')
    is_overdue = po['expected_date'] and po['expected_date'] < today and po['status'] not in ['received', 'cancelled']
    
    return render_template('po_detail.html',
                          po=po,
                          job=job,
                          line_items=line_items,
                          receipts=receipts,
                          total_value=total_value,
                          items_fully_received=items_fully_received,
                          is_overdue=is_overdue)


@app.route('/purchasing/po/<int:po_id>/edit', methods=['GET', 'POST'])
@login_required
def po_edit(po_id):
    """Edit purchase order (draft only)"""
    conn = get_db()
    po = conn.execute('SELECT * FROM purchase_orders WHERE id = ?', (po_id,)).fetchone()
    
    if not po:
        conn.close()
        flash('Purchase order not found.', 'danger')
        return redirect(url_for('purchasing_dashboard'))
    
    if po['status'] != 'draft':
        conn.close()
        flash('Only draft POs can be edited.', 'warning')
        return redirect(url_for('po_detail', po_id=po_id))
    
    if request.method == 'POST':
        # Update PO header
        conn.execute('''
            UPDATE purchase_orders SET
                po_number = ?, job_id = ?, vendor_id = ?, vendor_name = ?,
                order_date = ?, expected_date = ?, notes = ?
            WHERE id = ?
        ''', (
            request.form.get('po_number'),
            request.form.get('job_id') or None,
            request.form.get('vendor_id') or None,
            request.form.get('vendor_name'),
            request.form.get('order_date'),
            request.form.get('expected_date'),
            request.form.get('notes'),
            po_id
        ))
        
        # Delete existing line items
        conn.execute('DELETE FROM po_line_items WHERE po_id = ?', (po_id,))
        
        # Re-insert line items
        descriptions = request.form.getlist('item_description[]')
        categories = request.form.getlist('item_category[]')
        quantities = request.form.getlist('item_qty[]')
        units = request.form.getlist('item_unit[]')
        prices = request.form.getlist('item_price[]')
        heats = request.form.getlist('item_heat[]')
        
        for i, desc in enumerate(descriptions):
            if desc.strip():
                conn.execute('''
                    INSERT INTO po_line_items (po_id, item_number, category, description, 
                        quantity_ordered, unit, unit_price, heat_number, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending')
                ''', (
                    po_id, i + 1,
                    categories[i] if i < len(categories) else 'misc',
                    desc.strip(),
                    float(quantities[i]) if i < len(quantities) and quantities[i] else 0,
                    units[i] if i < len(units) else 'ea',
                    float(prices[i]) if i < len(prices) and prices[i] else 0,
                    heats[i] if i < len(heats) else None
                ))
        
        # Check if submitting
        if request.form.get('action') == 'submit':
            conn.execute("UPDATE purchase_orders SET status = 'submitted' WHERE id = ?", (po_id,))
        
        conn.commit()
        conn.close()
        
        flash('PO updated successfully.', 'success')
        return redirect(url_for('po_detail', po_id=po_id))
    
    # GET - show form
    line_items = conn.execute('SELECT * FROM po_line_items WHERE po_id = ? ORDER BY item_number', (po_id,)).fetchall()
    jobs = conn.execute('SELECT id, number, addendum, description FROM jobs WHERE archived = 0 ORDER BY number DESC').fetchall()
    vendors = conn.execute('SELECT id, name FROM vendors ORDER BY name').fetchall()
    conn.close()
    
    return render_template('po_form.html',
                          po=po,
                          line_items=line_items,
                          jobs=jobs,
                          vendors=vendors,
                          today=now_iso()[:10])


@app.route('/purchasing/po/<int:po_id>/submit', methods=['POST'])
@login_required
def po_submit(po_id):
    """Submit PO to vendor"""
    conn = get_db()
    conn.execute("UPDATE purchase_orders SET status = 'submitted', order_date = ? WHERE id = ? AND status = 'draft'", 
                 (now_iso()[:10], po_id))
    conn.execute("UPDATE po_line_items SET status = 'ordered' WHERE po_id = ?", (po_id,))
    conn.commit()
    conn.close()
    flash('PO submitted to vendor.', 'success')
    return redirect(url_for('po_detail', po_id=po_id))


@app.route('/purchasing/po/<int:po_id>/receive', methods=['GET', 'POST'])
@login_required
def po_receive(po_id):
    """Receive items on a PO"""
    conn = get_db()
    
    po = conn.execute('SELECT * FROM purchase_orders WHERE id = ?', (po_id,)).fetchone()
    if not po:
        conn.close()
        flash('Purchase order not found.', 'danger')
        return redirect(url_for('purchasing_dashboard'))
    
    job = None
    if po['job_id']:
        job = conn.execute('SELECT * FROM jobs WHERE id = ?', (po['job_id'],)).fetchone()
    
    if request.method == 'POST':
        receipt_date = request.form.get('receipt_date', now_iso()[:10])
        packing_slip = request.form.get('packing_slip', '')
        notes = request.form.get('notes', '')
        
        item_ids = request.form.getlist('item_id[]')
        qtys_received = request.form.getlist('qty_received[]')
        heat_numbers = request.form.getlist('heat_number[]')
        
        any_received = False
        
        for i, item_id in enumerate(item_ids):
            qty = float(qtys_received[i]) if qtys_received[i] else 0
            heat = heat_numbers[i] if i < len(heat_numbers) else None
            
            if qty > 0:
                any_received = True
                
                # Update line item
                conn.execute('''
                    UPDATE po_line_items SET 
                        quantity_received = quantity_received + ?,
                        heat_number = COALESCE(?, heat_number),
                        last_updated = ?
                    WHERE id = ?
                ''', (qty, heat, now_iso(), item_id))
                
                # Check if fully received
                item = conn.execute('SELECT quantity_ordered, quantity_received FROM po_line_items WHERE id = ?', (item_id,)).fetchone()
                if item['quantity_received'] >= item['quantity_ordered']:
                    conn.execute("UPDATE po_line_items SET status = 'received' WHERE id = ?", (item_id,))
                else:
                    conn.execute("UPDATE po_line_items SET status = 'partial' WHERE id = ?", (item_id,))
                
                # Insert receipt record
                conn.execute('''
                    INSERT INTO po_receipts (po_id, line_item_id, quantity_received, receipt_date, 
                        received_by, packing_slip, notes, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (po_id, item_id, qty, receipt_date, session['user_name'], packing_slip, notes, now_iso()))
        
        if any_received:
            # Update PO status
            all_received = conn.execute('''
                SELECT COUNT(*) FROM po_line_items 
                WHERE po_id = ? AND quantity_received < quantity_ordered
            ''', (po_id,)).fetchone()[0]
            
            if all_received == 0:
                conn.execute("UPDATE purchase_orders SET status = 'received' WHERE id = ?", (po_id,))
            else:
                conn.execute("UPDATE purchase_orders SET status = 'partial' WHERE id = ?", (po_id,))
            
            # Log audit
            if po['job_id']:
                log_audit(po['job_id'], f'PO Receipt: {po["po_number"]}', 'Items received', 
                         session['user_id'], session['user_name'])
            
            conn.commit()
            flash('Items received successfully.', 'success')
        else:
            flash('No items were received.', 'warning')
        
        conn.close()
        return redirect(url_for('po_detail', po_id=po_id))
    
    # GET - show receive form
    line_items = conn.execute('SELECT * FROM po_line_items WHERE po_id = ? ORDER BY item_number', (po_id,)).fetchall()
    conn.close()
    
    return render_template('po_receive.html',
                          po=po,
                          job=job,
                          line_items=line_items,
                          today=now_iso()[:10])


@app.route('/purchasing/po/<int:po_id>/delete', methods=['POST'])
@role_required('foreman')
def po_delete(po_id):
    """Delete a draft PO"""
    conn = get_db()
    po = conn.execute('SELECT * FROM purchase_orders WHERE id = ? AND status = "draft"', (po_id,)).fetchone()
    
    if not po:
        conn.close()
        flash('Can only delete draft POs.', 'warning')
        return redirect(url_for('purchasing_dashboard'))
    
    conn.execute('DELETE FROM purchase_orders WHERE id = ?', (po_id,))
    conn.commit()
    conn.close()
    
    flash(f'PO {po["po_number"]} deleted.', 'info')
    return redirect(url_for('purchasing_dashboard'))


@app.route('/job/<int:job_id>/purchasing')
@login_required
def job_purchasing(job_id):
    """View purchasing for a specific job"""
    return redirect(url_for('purchasing_dashboard', job_id=job_id))


# ============== Reports Routes ==============

@app.route('/reports')
@login_required
def reports_dashboard():
    """Reports and analytics dashboard"""
    from datetime import datetime, timedelta
    
    date_range = request.args.get('range', type=int, default=30)
    location = request.args.get('location', 'All')
    
    conn = get_db()
    today = datetime.now()
    start_date = (today - timedelta(days=date_range)).strftime('%Y-%m-%d')
    today_str = today.strftime('%Y-%m-%d')
    
    # Location filter helper
    def loc_filter(prefix=''):
        if location == 'All':
            return '', []
        return f" AND ({prefix}location = ? OR {prefix}location LIKE ?)", [location, f'%{location}%']
    
    loc_sql, loc_params = loc_filter()
    loc_sql_j, loc_params_j = loc_filter('j.')
    
    # Summary stats
    jobs_completed = conn.execute(f'''
        SELECT COUNT(*) FROM jobs 
        WHERE archived = 1 AND created_at >= ? {loc_sql}
    ''', [start_date] + loc_params).fetchone()[0]
    
    jobs_active = conn.execute(f'''
        SELECT COUNT(*) FROM jobs 
        WHERE archived = 0 AND is_draft = 0 {loc_sql}
    ''', loc_params).fetchone()[0]
    
    # Average completion time
    avg_completion = conn.execute(f'''
        SELECT AVG(julianday(
            (SELECT MAX(finish_timestamp) FROM job_workcenters WHERE job_id = jobs.id)
        ) - julianday(created_at))
        FROM jobs 
        WHERE archived = 1 AND created_at >= ? {loc_sql}
    ''', [start_date] + loc_params).fetchone()[0]
    avg_completion_days = round(avg_completion, 1) if avg_completion else 0
    
    # On-time percentage
    on_time_query = conn.execute(f'''
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN (SELECT MAX(finish_timestamp) FROM job_workcenters WHERE job_id = jobs.id) <= current_ship_date THEN 1 ELSE 0 END) as on_time
        FROM jobs 
        WHERE archived = 1 AND created_at >= ? AND current_ship_date IS NOT NULL {loc_sql}
    ''', [start_date] + loc_params).fetchone()
    
    if on_time_query['total'] > 0:
        on_time_pct = round((on_time_query['on_time'] or 0) / on_time_query['total'] * 100)
    else:
        on_time_pct = 100
    
    summary = {
        'jobs_completed': jobs_completed,
        'jobs_active': jobs_active,
        'avg_completion_days': avg_completion_days,
        'on_time_pct': on_time_pct
    }
    
    # Completion over time (weekly buckets)
    completion_data = []
    completion_labels = []
    
    for i in range(min(date_range // 7, 12), -1, -1):
        week_end = today - timedelta(days=i * 7)
        week_start = week_end - timedelta(days=7)
        
        count = conn.execute(f'''
            SELECT COUNT(*) FROM jobs 
            WHERE archived = 1 
            AND (SELECT MAX(finish_timestamp) FROM job_workcenters WHERE job_id = jobs.id) 
                BETWEEN ? AND ? {loc_sql}
        ''', [week_start.strftime('%Y-%m-%d'), week_end.strftime('%Y-%m-%d')] + loc_params).fetchone()[0]
        
        completion_data.append(count)
        completion_labels.append(week_end.strftime('%m/%d'))
    
    # Priority distribution
    priority_counts = conn.execute(f'''
        SELECT priority, COUNT(*) as count FROM jobs 
        WHERE archived = 0 AND is_draft = 0 {loc_sql}
        GROUP BY priority
    ''', loc_params).fetchall()
    
    priority_map = {4: 0, 3: 0, 2: 0, 1: 0}
    for p in priority_counts:
        if p['priority'] in priority_map:
            priority_map[p['priority']] = p['count']
    priority_data = [priority_map[4], priority_map[3], priority_map[2], priority_map[1]]
    
    # Workcenter stats
    workcenter_stats = []
    max_hours = 1
    
    wc_data = conn.execute(f'''
        SELECT jw.workcenter_name,
               COUNT(*) as count,
               AVG((julianday(jw.finish_timestamp) - julianday(jw.start_timestamp)) * 24) as avg_hours
        FROM job_workcenters jw
        JOIN jobs j ON jw.job_id = j.id
        WHERE jw.status = 2 AND jw.start_timestamp IS NOT NULL AND jw.finish_timestamp IS NOT NULL
        AND j.created_at >= ? {loc_sql_j}
        GROUP BY jw.workcenter_name
        ORDER BY avg_hours DESC
    ''', [start_date] + loc_params_j).fetchall()
    
    if wc_data:
        max_hours = max(w['avg_hours'] or 1 for w in wc_data)
    
    for wc in wc_data:
        avg_h = round(wc['avg_hours'] or 0, 1)
        workcenter_stats.append({
            'name': wc['workcenter_name'],
            'count': wc['count'],
            'avg_hours': avg_h,
            'pct': round((avg_h / max_hours) * 100) if max_hours > 0 else 0
        })
    
    # Hold analysis
    total_holds = conn.execute(f'''
        SELECT COUNT(*) FROM job_workcenters jw
        JOIN jobs j ON jw.job_id = j.id
        WHERE jw.hold_status = 1 OR jw.hold_reason IS NOT NULL
        AND j.created_at >= ? {loc_sql_j}
    ''', [start_date] + loc_params_j).fetchone()[0]
    
    current_holds = conn.execute(f'''
        SELECT COUNT(DISTINCT job_id) FROM job_workcenters jw
        JOIN jobs j ON jw.job_id = j.id
        WHERE jw.hold_status = 1 {loc_sql_j}
    ''', loc_params_j).fetchone()[0]
    
    hold_reasons = conn.execute(f'''
        SELECT jw.hold_reason as reason, COUNT(*) as count
        FROM job_workcenters jw
        JOIN jobs j ON jw.job_id = j.id
        WHERE jw.hold_reason IS NOT NULL AND jw.hold_reason != ''
        AND j.created_at >= ? {loc_sql_j}
        GROUP BY jw.hold_reason
        ORDER BY count DESC
    ''', [start_date] + loc_params_j).fetchall()
    
    hold_by_reason = []
    for hr in hold_reasons:
        hold_by_reason.append({
            'reason': hr['reason'],
            'count': hr['count'],
            'pct': round(hr['count'] / total_holds * 100) if total_holds > 0 else 0
        })
    
    hold_stats = {
        'total_holds': total_holds,
        'current_holds': current_holds,
        'avg_hold_days': 0,  # Would need hold timestamps to calculate
        'by_reason': hold_by_reason
    }
    
    # PO stats
    total_pos = conn.execute('''
        SELECT COUNT(*) FROM purchase_orders WHERE created_at >= ?
    ''', (start_date,)).fetchone()[0]
    
    total_po_value = conn.execute('''
        SELECT COALESCE(SUM(li.quantity_ordered * li.unit_price), 0)
        FROM po_line_items li
        JOIN purchase_orders po ON li.po_id = po.id
        WHERE po.created_at >= ?
    ''', (start_date,)).fetchone()[0]
    
    overdue_pos = conn.execute('''
        SELECT COUNT(*) FROM purchase_orders 
        WHERE status IN ('submitted', 'confirmed', 'partial')
        AND expected_date < ?
    ''', (today_str,)).fetchone()[0]
    
    # Avg delivery days for received POs
    avg_delivery = conn.execute('''
        SELECT AVG(julianday(
            (SELECT MAX(created_at) FROM po_receipts WHERE po_id = purchase_orders.id)
        ) - julianday(order_date))
        FROM purchase_orders 
        WHERE status = 'received' AND order_date IS NOT NULL AND created_at >= ?
    ''', (start_date,)).fetchone()[0]
    
    # Vendors
    vendor_stats = conn.execute('''
        SELECT po.vendor_name as name, 
               COUNT(*) as count,
               SUM(li.quantity_ordered * li.unit_price) as total_value,
               AVG(julianday(
                   (SELECT MAX(created_at) FROM po_receipts WHERE po_id = po.id)
               ) - julianday(po.order_date)) as avg_days
        FROM purchase_orders po
        LEFT JOIN po_line_items li ON po.id = li.po_id
        WHERE po.created_at >= ?
        GROUP BY po.vendor_name
        ORDER BY count DESC
    ''', (start_date,)).fetchall()
    
    po_stats = {
        'total_pos': total_pos,
        'total_value': f"{total_po_value:,.2f}",
        'avg_delivery_days': round(avg_delivery, 1) if avg_delivery else '—',
        'overdue': overdue_pos,
        'by_vendor': [dict(v) for v in vendor_stats]
    }
    
    # Location breakdown
    location_stats = []
    for loc in ['SG', 'WW', 'SG+WW']:
        active = conn.execute('''
            SELECT COUNT(*) FROM jobs 
            WHERE archived = 0 AND is_draft = 0 AND location = ?
        ''', (loc,)).fetchone()[0]
        
        completed = conn.execute('''
            SELECT COUNT(*) FROM jobs 
            WHERE archived = 1 AND location = ? AND created_at >= ?
        ''', (loc, start_date)).fetchone()[0]
        
        on_hold = conn.execute('''
            SELECT COUNT(DISTINCT j.id) FROM jobs j
            JOIN job_workcenters jw ON j.id = jw.job_id
            WHERE jw.hold_status = 1 AND j.location = ?
        ''', (loc,)).fetchone()[0]
        
        location_stats.append({
            'location': loc,
            'active': active,
            'completed': completed,
            'on_hold': on_hold
        })
    
    conn.close()
    
    return render_template('reports.html',
                          date_range=date_range,
                          location=location,
                          summary=summary,
                          completion_labels=completion_labels,
                          completion_data=completion_data,
                          priority_data=priority_data,
                          workcenter_stats=workcenter_stats,
                          hold_stats=hold_stats,
                          po_stats=po_stats,
                          location_stats=location_stats)


@app.route('/reports/export')
@login_required
def reports_export():
    """Export reports to Excel"""
    from datetime import datetime, timedelta
    from io import BytesIO
    
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, PatternFill
    except ImportError:
        flash('Excel export requires openpyxl. Please install it.', 'danger')
        return redirect(url_for('reports_dashboard'))
    
    date_range = request.args.get('range', type=int, default=30)
    location = request.args.get('location', 'All')
    
    conn = get_db()
    today = datetime.now()
    start_date = (today - timedelta(days=date_range)).strftime('%Y-%m-%d')
    
    wb = Workbook()
    
    # Jobs Sheet
    ws_jobs = wb.active
    ws_jobs.title = "Jobs"
    
    jobs_query = '''
        SELECT j.number, j.addendum, j.description, j.location, j.priority,
               j.current_ship_date, j.created_at, j.archived,
               (SELECT MAX(finish_timestamp) FROM job_workcenters WHERE job_id = j.id) as completed_at
        FROM jobs j
        WHERE j.created_at >= ?
    '''
    params = [start_date]
    if location != 'All':
        jobs_query += ' AND (j.location = ? OR j.location LIKE ?)'
        params.extend([location, f'%{location}%'])
    jobs_query += ' ORDER BY j.created_at DESC'
    
    jobs = conn.execute(jobs_query, params).fetchall()
    
    headers = ['Job #', 'Addendum', 'Description', 'Location', 'Priority', 'Ship Date', 'Created', 'Completed', 'Status']
    ws_jobs.append(headers)
    
    for cell in ws_jobs[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill(start_color='800000', end_color='800000', fill_type='solid')
        cell.font = Font(bold=True, color='FFFFFF')
    
    priority_names = {4: 'Hot', 3: 'Rush', 2: 'Standard', 1: 'Backlog'}
    for job in jobs:
        ws_jobs.append([
            job['number'],
            job['addendum'],
            job['description'],
            job['location'],
            priority_names.get(job['priority'], 'Standard'),
            job['current_ship_date'],
            job['created_at'][:10] if job['created_at'] else '',
            job['completed_at'][:10] if job['completed_at'] else '',
            'Completed' if job['archived'] else 'Active'
        ])
    
    # Workcenter Performance Sheet
    ws_wc = wb.create_sheet("Workcenter Performance")
    ws_wc.append(['Workcenter', 'Jobs Completed', 'Avg Hours', 'Total Hours'])
    
    for cell in ws_wc[1]:
        cell.font = Font(bold=True)
    
    wc_stats = conn.execute('''
        SELECT jw.workcenter_name,
               COUNT(*) as count,
               AVG((julianday(jw.finish_timestamp) - julianday(jw.start_timestamp)) * 24) as avg_hours,
               SUM((julianday(jw.finish_timestamp) - julianday(jw.start_timestamp)) * 24) as total_hours
        FROM job_workcenters jw
        JOIN jobs j ON jw.job_id = j.id
        WHERE jw.status = 2 AND j.created_at >= ?
        GROUP BY jw.workcenter_name
        ORDER BY count DESC
    ''', (start_date,)).fetchall()
    
    for wc in wc_stats:
        ws_wc.append([
            wc['workcenter_name'],
            wc['count'],
            round(wc['avg_hours'] or 0, 2),
            round(wc['total_hours'] or 0, 2)
        ])
    
    # PO Sheet
    ws_po = wb.create_sheet("Purchase Orders")
    ws_po.append(['PO #', 'Vendor', 'Job', 'Status', 'Order Date', 'Expected', 'Total Value'])
    
    for cell in ws_po[1]:
        cell.font = Font(bold=True)
    
    pos = conn.execute('''
        SELECT po.po_number, po.vendor_name, j.number as job_number, j.addendum,
               po.status, po.order_date, po.expected_date,
               (SELECT SUM(quantity_ordered * unit_price) FROM po_line_items WHERE po_id = po.id) as total_value
        FROM purchase_orders po
        LEFT JOIN jobs j ON po.job_id = j.id
        WHERE po.created_at >= ?
        ORDER BY po.created_at DESC
    ''', (start_date,)).fetchall()
    
    for po in pos:
        job_str = f"#{po['job_number']}{po['addendum']}" if po['job_number'] else ''
        ws_po.append([
            po['po_number'],
            po['vendor_name'],
            job_str,
            po['status'],
            po['order_date'],
            po['expected_date'],
            round(po['total_value'] or 0, 2)
        ])
    
    conn.close()
    
    # Save to BytesIO
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    
    filename = f"LaX_Report_{today.strftime('%Y%m%d')}_{date_range}days.xlsx"
    
    from flask import send_file
    return send_file(output, download_name=filename, as_attachment=True,
                    mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


# ============== Calendar Routes ==============

@app.route('/calendar')
@login_required
def calendar_view():
    """Calendar view of ship dates, PO deliveries, and galvanizing"""
    from datetime import datetime, timedelta
    import calendar
    
    # Get parameters
    today = datetime.now()
    year = request.args.get('year', type=int, default=today.year)
    month = request.args.get('month', type=int, default=today.month)
    location_filter = request.args.get('location', 'All')
    show_pos = request.args.get('show_pos', '1') == '1'
    show_galv = request.args.get('show_galv', '1') == '1'
    
    # Calculate month navigation
    if month == 1:
        prev_month = type('obj', (object,), {'year': year - 1, 'month': 12})()
    else:
        prev_month = type('obj', (object,), {'year': year, 'month': month - 1})()
    
    if month == 12:
        next_month = type('obj', (object,), {'year': year + 1, 'month': 1})()
    else:
        next_month = type('obj', (object,), {'year': year, 'month': month + 1})()
    
    month_name = calendar.month_name[month]
    
    # Build calendar weeks
    cal = calendar.Calendar(firstweekday=6)  # Sunday first
    month_days = cal.monthdatescalendar(year, month)
    
    conn = get_db()
    
    # Get all events for the visible date range
    first_day = month_days[0][0]
    last_day = month_days[-1][-1]
    
    # Jobs with ship dates
    job_query = '''
        SELECT id, number, addendum, description, current_ship_date, priority, location,
               (SELECT hold_status FROM job_workcenters WHERE job_id = jobs.id AND hold_status = 1 LIMIT 1) as on_hold
        FROM jobs 
        WHERE archived = 0 AND is_draft = 0
        AND current_ship_date BETWEEN ? AND ?
    '''
    job_params = [first_day.strftime('%Y-%m-%d'), last_day.strftime('%Y-%m-%d')]
    
    if location_filter != 'All':
        job_query += ' AND (location = ? OR location LIKE ?)'
        job_params.extend([location_filter, f'%{location_filter}%'])
    
    jobs = conn.execute(job_query, job_params).fetchall()
    
    # PO expected deliveries
    pos = []
    if show_pos:
        pos = conn.execute('''
            SELECT id, po_number, vendor_name, expected_date, job_id
            FROM purchase_orders 
            WHERE status IN ('submitted', 'confirmed', 'partial')
            AND expected_date BETWEEN ? AND ?
        ''', (first_day.strftime('%Y-%m-%d'), last_day.strftime('%Y-%m-%d'))).fetchall()
    
    # Galvanizing (from BOLs - ship dates and expected return)
    galv_events = []
    if show_galv:
        # This assumes galv tracking is in BOLs or a galv table
        # For now, check if there's galv workcenter data
        galv_data = conn.execute('''
            SELECT j.id as job_id, j.number as job_number, j.addendum as job_addendum,
                   jw.start_timestamp as ship_date, jw.finish_timestamp as return_date
            FROM job_workcenters jw
            JOIN jobs j ON jw.job_id = j.id
            WHERE jw.workcenter_name = 'Galvanizing'
            AND j.archived = 0
            AND (jw.start_timestamp BETWEEN ? AND ? OR jw.finish_timestamp BETWEEN ? AND ?)
        ''', (first_day.strftime('%Y-%m-%d'), last_day.strftime('%Y-%m-%d'),
              first_day.strftime('%Y-%m-%d'), last_day.strftime('%Y-%m-%d'))).fetchall()
        
        for g in galv_data:
            if g['ship_date']:
                galv_events.append({
                    'type': 'galv-ship',
                    'date': g['ship_date'][:10],
                    'job_id': g['job_id'],
                    'job_number': g['job_number'],
                    'job_addendum': g['job_addendum']
                })
            if g['return_date']:
                galv_events.append({
                    'type': 'galv-return',
                    'date': g['return_date'][:10],
                    'job_id': g['job_id'],
                    'job_number': g['job_number'],
                    'job_addendum': g['job_addendum']
                })
    
    # Build events by date
    events_by_date = {}
    
    for job in jobs:
        date_str = job['current_ship_date']
        if date_str not in events_by_date:
            events_by_date[date_str] = []
        events_by_date[date_str].append({
            'type': 'job',
            'priority': job['priority'],
            'label': f"#{job['number']}{job['addendum']}",
            'title': f"Job #{job['number']}{job['addendum']} - {job['description'] or ''}",
            'url': url_for('job_detail', job_id=job['id']),
            'on_hold': job['on_hold']
        })
    
    for po in pos:
        date_str = po['expected_date']
        if date_str not in events_by_date:
            events_by_date[date_str] = []
        events_by_date[date_str].append({
            'type': 'po',
            'priority': 0,
            'label': po['po_number'],
            'title': f"PO {po['po_number']} - {po['vendor_name'] or 'Unknown vendor'}",
            'url': url_for('po_detail', po_id=po['id']),
            'on_hold': False
        })
    
    for galv in galv_events:
        date_str = galv['date']
        if date_str not in events_by_date:
            events_by_date[date_str] = []
        events_by_date[date_str].append({
            'type': galv['type'],
            'priority': 0,
            'label': f"#{galv['job_number']}{galv['job_addendum']}",
            'title': f"Galv {'Ship' if galv['type'] == 'galv-ship' else 'Return'} - Job #{galv['job_number']}{galv['job_addendum']}",
            'url': url_for('job_detail', job_id=galv['job_id']),
            'on_hold': False
        })
    
    # Build calendar weeks with events
    calendar_weeks = []
    today_str = today.strftime('%Y-%m-%d')
    
    for week in month_days:
        week_data = []
        for day in week:
            day_str = day.strftime('%Y-%m-%d')
            day_events = events_by_date.get(day_str, [])
            # Sort events: jobs by priority (high first), then POs, then galv
            day_events.sort(key=lambda e: (0 if e['type'] == 'job' else 1, -e.get('priority', 0)))
            
            week_data.append({
                'day': day.day,
                'date': day_str,
                'is_today': day_str == today_str,
                'in_month': day.month == month,
                'events': day_events
            })
        calendar_weeks.append(week_data)
    
    # Upcoming this week
    week_end = today + timedelta(days=7)
    
    upcoming_jobs = conn.execute('''
        SELECT id, number, addendum, current_ship_date, priority,
               (SELECT hold_status FROM job_workcenters WHERE job_id = jobs.id AND hold_status = 1 LIMIT 1) as hold_status
        FROM jobs 
        WHERE archived = 0 AND is_draft = 0
        AND current_ship_date BETWEEN ? AND ?
        ORDER BY priority DESC, current_ship_date ASC
    ''', (today.strftime('%Y-%m-%d'), week_end.strftime('%Y-%m-%d'))).fetchall()
    
    upcoming_pos = []
    if show_pos:
        upcoming_pos = conn.execute('''
            SELECT id, po_number, vendor_name, expected_date
            FROM purchase_orders 
            WHERE status IN ('submitted', 'confirmed', 'partial')
            AND expected_date BETWEEN ? AND ?
            ORDER BY expected_date ASC
        ''', (today.strftime('%Y-%m-%d'), week_end.strftime('%Y-%m-%d'))).fetchall()
    
    upcoming_galv = []
    if show_galv:
        for galv in galv_events:
            galv_date = datetime.strptime(galv['date'], '%Y-%m-%d')
            if today <= galv_date <= week_end:
                upcoming_galv.append({
                    'type': 'Ship' if galv['type'] == 'galv-ship' else 'Return',
                    'date': galv['date'],
                    'job_id': galv['job_id'],
                    'job_number': galv['job_number'],
                    'job_addendum': galv['job_addendum']
                })
    
    conn.close()
    
    return render_template('calendar.html',
                          year=year,
                          month=month,
                          month_name=month_name,
                          prev_month=prev_month,
                          next_month=next_month,
                          calendar_weeks=calendar_weeks,
                          location_filter=location_filter,
                          show_pos=show_pos,
                          show_galv=show_galv,
                          upcoming_jobs=upcoming_jobs,
                          upcoming_pos=upcoming_pos,
                          upcoming_galv=upcoming_galv)


# ============== Notification Routes ==============

@app.route('/notifications')
@login_required
def notifications_list():
    """View notifications list"""
    filter_type = request.args.get('filter', '')
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    conn = get_db()
    
    # Build query based on filter
    query = 'SELECT * FROM notifications WHERE user_id = ?'
    params = [session['user_id']]
    
    if filter_type == 'unread':
        query += ' AND is_read = 0'
    elif filter_type == 'job':
        query += ' AND type IN ("job_assigned", "job_completed", "blueprint_approved")'
    elif filter_type == 'po':
        query += ' AND type IN ("po_created", "po_received")'
    elif filter_type == 'hold':
        query += ' AND type IN ("hold_placed", "hold_released")'
    
    query += ' ORDER BY created_at DESC LIMIT ? OFFSET ?'
    params.extend([per_page + 1, (page - 1) * per_page])
    
    notifications = conn.execute(query, params).fetchall()
    
    # Check if there are more
    has_more = len(notifications) > per_page
    if has_more:
        notifications = notifications[:per_page]
    
    # Get unread count
    unread_count = conn.execute(
        'SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0',
        (session['user_id'],)
    ).fetchone()[0]
    
    conn.close()
    
    return render_template('notifications.html',
                          notifications=notifications,
                          filter=filter_type,
                          page=page,
                          has_more=has_more,
                          unread_count=unread_count)


@app.route('/notifications/<int:notif_id>/read', methods=['POST'])
@login_required
def notification_mark_read(notif_id):
    """Mark a notification as read"""
    conn = get_db()
    conn.execute(
        'UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?',
        (notif_id, session['user_id'])
    )
    conn.commit()
    conn.close()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'success': True})
    return redirect(url_for('notifications_list'))


@app.route('/notifications/mark-all-read', methods=['POST'])
@login_required
def notifications_mark_all_read():
    """Mark all notifications as read"""
    conn = get_db()
    conn.execute(
        'UPDATE notifications SET is_read = 1 WHERE user_id = ?',
        (session['user_id'],)
    )
    conn.commit()
    conn.close()
    
    flash('All notifications marked as read.', 'success')
    return redirect(url_for('notifications_list'))


@app.route('/notifications/<int:notif_id>/delete', methods=['POST'])
@login_required
def notification_delete(notif_id):
    """Delete a notification"""
    conn = get_db()
    conn.execute(
        'DELETE FROM notifications WHERE id = ? AND user_id = ?',
        (notif_id, session['user_id'])
    )
    conn.commit()
    conn.close()
    
    return redirect(url_for('notifications_list'))


@app.route('/notifications/preferences', methods=['GET', 'POST'])
@login_required
def notification_preferences():
    """View/update notification preferences"""
    conn = get_db()
    
    if request.method == 'POST':
        # Update preferences
        conn.execute('''
            INSERT OR REPLACE INTO notification_preferences 
            (user_id, email_enabled, email_job_assigned, email_hold_placed, email_hold_released,
             email_job_completed, email_po_received, email_mention, inapp_enabled)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            session['user_id'],
            1 if request.form.get('email_enabled') else 0,
            1 if request.form.get('email_job_assigned') else 0,
            1 if request.form.get('email_hold_placed') else 0,
            1 if request.form.get('email_hold_released') else 0,
            1 if request.form.get('email_job_completed') else 0,
            1 if request.form.get('email_po_received') else 0,
            1 if request.form.get('email_mention') else 0,
            1 if request.form.get('inapp_enabled') else 0
        ))
        conn.commit()
        conn.close()
        
        flash('Notification preferences saved.', 'success')
        return redirect(url_for('notification_preferences'))
    
    # GET - show form
    prefs = get_user_notification_prefs(session['user_id'])
    conn.close()
    
    return render_template('notification_preferences.html', prefs=prefs)


@app.route('/api/notifications/count')
@login_required
def api_notification_count():
    """API endpoint to get unread notification count"""
    count = get_unread_notification_count(session['user_id'])
    return jsonify({'count': count})


@app.route('/api/notifications/recent')
@login_required
def api_notifications_recent():
    """API endpoint to get recent notifications for dropdown"""
    conn = get_db()
    notifications = conn.execute('''
        SELECT id, type, title, message, link, is_read, created_at
        FROM notifications 
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT 5
    ''', (session['user_id'],)).fetchall()
    conn.close()
    
    return jsonify([dict(n) for n in notifications])


# ============== Truck Scheduling Routes ==============

@app.route('/shipping/trucks')
@role_required('manager')
def truck_list():
    """List all scheduled trucks"""
    from datetime import datetime, timedelta
    
    status_filter = request.args.get('status', '')
    type_filter = request.args.get('type', '')
    date_filter = request.args.get('date', '')
    
    conn = get_db()
    
    # Build query
    query = '''
        SELECT t.*, c.name as carrier_name, v.name as galvanizer_name,
               (SELECT COUNT(*) FROM truck_jobs WHERE truck_id = t.id) as job_count,
               (SELECT COUNT(*) FROM truck_stops WHERE truck_id = t.id) as stop_count
        FROM scheduled_trucks t
        LEFT JOIN carriers c ON t.carrier_id = c.id
        LEFT JOIN vendors v ON t.galvanizer_vendor_id = v.id
        WHERE 1=1
    '''
    params = []
    
    if status_filter:
        query += ' AND t.status = ?'
        params.append(status_filter)
    
    if type_filter:
        query += ' AND t.truck_type = ?'
        params.append(type_filter)
    
    if date_filter:
        query += ' AND t.scheduled_date = ?'
        params.append(date_filter)
    
    query += ' ORDER BY t.scheduled_date ASC, t.time_window ASC'
    
    trucks = conn.execute(query, params).fetchall()
    
    # Get upcoming trucks for dashboard
    today = datetime.now().strftime('%Y-%m-%d')
    upcoming = conn.execute('''
        SELECT t.*, c.name as carrier_name,
               (SELECT COUNT(*) FROM truck_jobs WHERE truck_id = t.id) as job_count
        FROM scheduled_trucks t
        LEFT JOIN carriers c ON t.carrier_id = c.id
        WHERE t.scheduled_date >= ? AND t.status != 'complete' AND t.status != 'cancelled'
        ORDER BY t.scheduled_date ASC, t.time_window ASC
        LIMIT 10
    ''', (today,)).fetchall()
    
    conn.close()
    
    return render_template('truck_list.html',
                          trucks=trucks,
                          upcoming=upcoming,
                          status_filter=status_filter,
                          type_filter=type_filter,
                          date_filter=date_filter,
                          today=today)


@app.route('/shipping/truck/schedule', methods=['GET', 'POST'])
@role_required('manager')
def truck_schedule():
    """Schedule a new truck with multi-stop route"""
    from datetime import datetime
    
    conn = get_db()
    
    if request.method == 'POST':
        truck_type = request.form.get('truck_type')
        direction = request.form.get('direction', 'inbound')
        carrier_type = request.form.get('carrier_type')
        carrier_id = request.form.get('carrier_id') or None
        carrier_name = request.form.get('carrier_name', '').strip()
        galvanizer_vendor_id = request.form.get('galvanizer_vendor_id') or None
        scheduled_date = request.form.get('scheduled_date')
        time_window = request.form.get('time_window')
        estimated_time = request.form.get('estimated_time') or None
        notes = request.form.get('notes', '').strip()
        
        # Validation
        if not truck_type:
            flash('Truck type is required.', 'danger')
            return redirect(request.url)
        
        if not scheduled_date:
            flash('Scheduled date is required.', 'danger')
            return redirect(request.url)
        
        # Create the truck
        truck_id = ScheduledTruck.create({
            'truck_type': truck_type,
            'direction': direction,
            'carrier_type': carrier_type,
            'carrier_id': carrier_id,
            'carrier_name': carrier_name,
            'galvanizer_vendor_id': galvanizer_vendor_id,
            'scheduled_date': scheduled_date,
            'time_window': time_window,
            'estimated_time': estimated_time,
            'notes': notes
        }, session['user_name'])
        
        if truck_id:
            # Process multi-stop route data
            stop_types = request.form.getlist('stop_location_type[]')
            stop_names = request.form.getlist('stop_location_name[]')
            stop_streets = request.form.getlist('stop_street[]')
            stop_cities = request.form.getlist('stop_city[]')
            stop_states = request.form.getlist('stop_state[]')
            stop_zips = request.form.getlist('stop_zip[]')
            stop_actions = request.form.getlist('stop_action[]')
            stop_windows = request.form.getlist('stop_time_window[]')
            stop_jobs_json = request.form.getlist('stop_jobs[]')
            
            stop_ids = []  # Track created stop IDs for job assignment
            
            for i, loc_type in enumerate(stop_types):
                if not loc_type:
                    continue
                
                # Build full address string
                street = stop_streets[i] if i < len(stop_streets) else ''
                city = stop_cities[i] if i < len(stop_cities) else ''
                state = stop_states[i] if i < len(stop_states) else ''
                zip_code = stop_zips[i] if i < len(stop_zips) else ''
                
                full_address = ', '.join(filter(None, [street, city, state, zip_code]))
                loc_name = stop_names[i] if i < len(stop_names) else ''
                if full_address and loc_name:
                    loc_name = f"{loc_name} - {full_address}"
                elif full_address:
                    loc_name = full_address
                
                stop_id = ScheduledTruck.add_stop(truck_id, {
                    'stop_order': i + 1,
                    'location_type': loc_type,
                    'location_name': loc_name,
                    'action': stop_actions[i] if i < len(stop_actions) else 'both',
                    'expected_date': scheduled_date,
                    'time_window': stop_windows[i] if i < len(stop_windows) else None,
                    'notes': ''
                })
                stop_ids.append((i, stop_id))
                
                # Process jobs assigned to this stop
                if i < len(stop_jobs_json) and stop_jobs_json[i]:
                    try:
                        job_ids = json.loads(stop_jobs_json[i])
                        for job_id in job_ids:
                            # Determine if pickup or dropoff based on action
                            action = stop_actions[i] if i < len(stop_actions) else 'both'
                            pickup_id = stop_id if action in ('pickup', 'both') else None
                            dropoff_id = stop_id if action in ('dropoff', 'both') else None
                            ScheduledTruck.add_job(truck_id, job_id, pickup_id, dropoff_id, '')
                    except (json.JSONDecodeError, TypeError):
                        pass
            
            conn.close()
            flash(f'Truck scheduled for {scheduled_date} with {len(stop_ids)} stops.', 'success')
            return redirect(url_for('truck_detail', truck_id=truck_id))
        else:
            flash('Error scheduling truck.', 'danger')
    
    # GET - show form
    carriers = conn.execute('SELECT * FROM carriers WHERE active = 1 ORDER BY use_count DESC, name').fetchall()
    galvanizers = conn.execute("SELECT * FROM vendors WHERE vendor_type = 'galvanizer' AND active = 1 ORDER BY name").fetchall()
    
    # Get jobs that might need shipping
    available_jobs = conn.execute('''
        SELECT j.id, j.number, j.addendum, j.description, j.location, j.current_ship_date
        FROM jobs j
        WHERE j.archived = 0 AND j.is_draft = 0
        ORDER BY j.current_ship_date ASC, j.number DESC
        LIMIT 100
    ''').fetchall()
    
    conn.close()
    
    today = datetime.now().strftime('%Y-%m-%d')
    
    return render_template('truck_form.html',
                          truck=None,
                          carriers=carriers,
                          galvanizers=galvanizers,
                          available_jobs=available_jobs,
                          today=today,
                          edit_mode=False)


@app.route('/shipping/truck/<int:truck_id>')
@role_required('manager')
def truck_detail(truck_id):
    """View truck details"""
    truck = ScheduledTruck.get_with_details(truck_id)
    
    if not truck:
        flash('Truck not found.', 'danger')
        return redirect(url_for('truck_list'))
    
    # Get stops
    stops = ScheduledTruck.get_stops(truck_id)
    
    # Get associated jobs
    jobs = ScheduledTruck.get_jobs(truck_id)
    
    # Get files attached to this truck
    conn = get_db()
    files = conn.execute('''
        SELECT * FROM file_attachments 
        WHERE truck_id = ? 
        ORDER BY uploaded_at DESC
    ''', (truck_id,)).fetchall()
    conn.close()
    
    return render_template('truck_detail.html',
                          truck=truck,
                          stops=stops,
                          jobs=jobs,
                          files=files)


@app.route('/shipping/truck/<int:truck_id>/edit', methods=['GET', 'POST'])
@role_required('manager')
def truck_edit(truck_id):
    """Edit truck details"""
    from datetime import datetime
    
    truck = ScheduledTruck.get_by_id(truck_id)
    if not truck:
        flash('Truck not found.', 'danger')
        return redirect(url_for('truck_list'))
    
    conn = get_db()
    
    if request.method == 'POST':
        data = {
            'truck_type': request.form.get('truck_type'),
            'direction': request.form.get('direction', 'inbound'),
            'carrier_type': request.form.get('carrier_type'),
            'carrier_id': request.form.get('carrier_id') or None,
            'carrier_name': request.form.get('carrier_name', '').strip(),
            'galvanizer_vendor_id': request.form.get('galvanizer_vendor_id') or None,
            'scheduled_date': request.form.get('scheduled_date'),
            'time_window': request.form.get('time_window'),
            'estimated_time': request.form.get('estimated_time') or None,
            'notes': request.form.get('notes', '').strip()
        }
        
        ScheduledTruck.update(truck_id, data)
        conn.close()
        
        flash('Truck updated.', 'success')
        return redirect(url_for('truck_detail', truck_id=truck_id))
    
    # GET - show form
    carriers = conn.execute('SELECT * FROM carriers WHERE active = 1 ORDER BY use_count DESC, name').fetchall()
    galvanizers = conn.execute("SELECT * FROM vendors WHERE vendor_type = 'galvanizer' AND active = 1 ORDER BY name").fetchall()
    available_jobs = conn.execute('''
        SELECT j.id, j.number, j.addendum, j.description, j.location, j.current_ship_date
        FROM jobs j
        WHERE j.archived = 0 AND j.is_draft = 0
        ORDER BY j.current_ship_date ASC, j.number DESC
        LIMIT 100
    ''').fetchall()
    
    conn.close()
    
    today = datetime.now().strftime('%Y-%m-%d')
    
    return render_template('truck_form.html',
                          truck=truck,
                          carriers=carriers,
                          galvanizers=galvanizers,
                          available_jobs=available_jobs,
                          today=today,
                          edit_mode=True)


@app.route('/shipping/truck/<int:truck_id>/status', methods=['POST'])
@role_required('manager')
def truck_update_status(truck_id):
    """Update truck status"""
    new_status = request.form.get('status')
    
    if new_status not in [s[0] for s in TRUCK_STATUSES]:
        flash('Invalid status.', 'danger')
        return redirect(url_for('truck_detail', truck_id=truck_id))
    
    ScheduledTruck.update_status(truck_id, new_status)
    
    status_name = dict(TRUCK_STATUSES).get(new_status, new_status)
    flash(f'Status updated to {status_name}.', 'success')
    return redirect(url_for('truck_detail', truck_id=truck_id))


@app.route('/shipping/truck/<int:truck_id>/delete', methods=['POST'])
@role_required('foreman')
def truck_delete(truck_id):
    """Delete a scheduled truck"""
    truck = ScheduledTruck.get_by_id(truck_id)
    
    if not truck:
        flash('Truck not found.', 'danger')
        return redirect(url_for('truck_list'))
    
    # Only allow deletion if not complete
    if truck['status'] == 'complete':
        flash('Cannot delete a completed truck record.', 'warning')
        return redirect(url_for('truck_detail', truck_id=truck_id))
    
    ScheduledTruck.delete(truck_id)
    flash('Truck record deleted.', 'info')
    return redirect(url_for('truck_list'))


@app.route('/shipping/truck/<int:truck_id>/add-job', methods=['POST'])
@role_required('manager')
def truck_add_job(truck_id):
    """Add a job to a truck"""
    job_id = request.form.get('job_id')
    pickup_stop_id = request.form.get('pickup_stop_id') or None
    dropoff_stop_id = request.form.get('dropoff_stop_id') or None
    notes = request.form.get('notes', '').strip()
    
    if not job_id:
        flash('Please select a job.', 'danger')
        return redirect(url_for('truck_detail', truck_id=truck_id))
    
    ScheduledTruck.add_job(truck_id, job_id, pickup_stop_id, dropoff_stop_id, notes)
    flash('Job added to truck.', 'success')
    return redirect(url_for('truck_detail', truck_id=truck_id))


@app.route('/shipping/truck/<int:truck_id>/remove-job/<int:job_id>', methods=['POST'])
@role_required('manager')
def truck_remove_job(truck_id, job_id):
    """Remove a job from a truck"""
    ScheduledTruck.remove_job(truck_id, job_id)
    flash('Job removed from truck.', 'info')
    return redirect(url_for('truck_detail', truck_id=truck_id))


@app.route('/shipping/truck/<int:truck_id>/add-stop', methods=['POST'])
@role_required('manager')
def truck_add_stop(truck_id):
    """Add a stop to a truck route"""
    stop_order = int(request.form.get('stop_order', 1))
    location_type = request.form.get('location_type')
    location_name = request.form.get('location_name', '').strip()
    action = request.form.get('action', 'both')
    expected_date = request.form.get('expected_date') or None
    time_window = request.form.get('time_window') or None
    notes = request.form.get('notes', '').strip()
    
    ScheduledTruck.add_stop(truck_id, {
        'stop_order': stop_order,
        'location_type': location_type,
        'location_name': location_name,
        'action': action,
        'expected_date': expected_date,
        'time_window': time_window,
        'notes': notes
    })
    
    flash('Stop added to route.', 'success')
    return redirect(url_for('truck_detail', truck_id=truck_id))


@app.route('/shipping/truck/stop/<int:stop_id>/status', methods=['POST'])
@role_required('manager')
def truck_stop_status(stop_id):
    """Update a stop's status"""
    new_status = request.form.get('status')
    actual_arrival = request.form.get('actual_arrival') or None
    actual_departure = request.form.get('actual_departure') or None
    
    conn = get_db()
    stop = conn.execute('SELECT truck_id FROM truck_stops WHERE id = ?', (stop_id,)).fetchone()
    
    if not stop:
        conn.close()
        flash('Stop not found.', 'danger')
        return redirect(url_for('truck_list'))
    
    truck_id = stop['truck_id']
    conn.close()
    
    ScheduledTruck.update_stop_status(stop_id, new_status, actual_arrival, actual_departure)
    
    flash('Stop status updated.', 'success')
    return redirect(url_for('truck_detail', truck_id=truck_id))


@app.route('/shipping/truck/stop/<int:stop_id>/delete', methods=['POST'])
@role_required('manager')
def truck_stop_delete(stop_id):
    """Delete a stop from a truck route"""
    conn = get_db()
    stop = conn.execute('SELECT truck_id FROM truck_stops WHERE id = ?', (stop_id,)).fetchone()
    
    if not stop:
        conn.close()
        flash('Stop not found.', 'danger')
        return redirect(url_for('truck_list'))
    
    truck_id = stop['truck_id']
    conn.close()
    
    ScheduledTruck.delete_stop(stop_id)
    flash('Stop removed from route.', 'info')
    return redirect(url_for('truck_detail', truck_id=truck_id))


@app.route('/api/trucks/upcoming')
@login_required
def api_trucks_upcoming():
    """API endpoint for upcoming trucks"""
    from datetime import datetime
    today = datetime.now().strftime('%Y-%m-%d')
    
    trucks = ScheduledTruck.get_upcoming(today, limit=10)
    return jsonify([dict(t) for t in trucks])


@app.route('/api/truck/<int:truck_id>/jobs')
@login_required
def api_truck_jobs(truck_id):
    """API endpoint to get jobs for a truck"""
    jobs = ScheduledTruck.get_jobs(truck_id)
    return jsonify([dict(j) for j in jobs])


# ============== Shipping Calendar Route ==============

@app.route('/shipping/calendar')
@role_required('manager')
def shipping_calendar():
    """Calendar view of scheduled trucks and shipments"""
    from datetime import datetime, timedelta
    import calendar
    
    today = datetime.now()
    
    # Support date parameter for direct linking
    date_param = request.args.get('date')
    if date_param:
        try:
            parsed_date = datetime.strptime(date_param, '%Y-%m-%d')
            year = parsed_date.year
            month = parsed_date.month
        except ValueError:
            year = request.args.get('year', type=int, default=today.year)
            month = request.args.get('month', type=int, default=today.month)
    else:
        year = request.args.get('year', type=int, default=today.year)
        month = request.args.get('month', type=int, default=today.month)
    
    # Month navigation
    if month == 1:
        prev_month = type('obj', (object,), {'year': year - 1, 'month': 12, 'name': 'December'})()
    else:
        prev_month = type('obj', (object,), {'year': year, 'month': month - 1, 'name': calendar.month_name[month - 1]})()
    
    if month == 12:
        next_month = type('obj', (object,), {'year': year + 1, 'month': 1, 'name': 'January'})()
    else:
        next_month = type('obj', (object,), {'year': year, 'month': month + 1, 'name': calendar.month_name[month + 1]})()
    
    month_name = calendar.month_name[month]
    
    # Build calendar (Sunday first)
    cal = calendar.Calendar(firstweekday=6)
    month_days = cal.monthdatescalendar(year, month)
    
    conn = get_db()
    
    # Get date range for query
    first_day = month_days[0][0]
    last_day = month_days[-1][-1]
    
    # Get all trucks in date range
    trucks_raw = conn.execute('''
        SELECT t.*, c.name as carrier_name,
               (SELECT COUNT(*) FROM truck_jobs WHERE truck_id = t.id) as job_count
        FROM scheduled_trucks t
        LEFT JOIN carriers c ON t.carrier_id = c.id
        WHERE t.scheduled_date BETWEEN ? AND ?
        ORDER BY t.scheduled_date, t.time_window
    ''', (first_day.strftime('%Y-%m-%d'), last_day.strftime('%Y-%m-%d'))).fetchall()
    
    # Group trucks by date
    trucks_by_date = {}
    for t in trucks_raw:
        date_str = t['scheduled_date']
        if date_str not in trucks_by_date:
            trucks_by_date[date_str] = []
        
        # Get stops for route summary
        stops = conn.execute('''
            SELECT location_type, location_name FROM truck_stops 
            WHERE truck_id = ? ORDER BY stop_order
        ''', (t['id'],)).fetchall()
        
        # Build origin/dest summary
        origin_short = 'Unknown'
        dest_short = 'Unknown'
        summary = ''
        
        if stops:
            first_stop = stops[0]
            last_stop = stops[-1] if len(stops) > 1 else stops[0]
            
            loc_abbrevs = {'site_sg': 'SG', 'site_ww': 'WW', 'galvanizer': 'Galv', 
                          'customer': 'Customer', 'vendor': 'Vendor'}
            
            origin_short = first_stop['location_name'][:10] if first_stop['location_name'] else loc_abbrevs.get(first_stop['location_type'], '?')
            dest_short = last_stop['location_name'][:10] if last_stop['location_name'] else loc_abbrevs.get(last_stop['location_type'], '?')
            summary = f"{origin_short} → {dest_short}"
        
        trucks_by_date[date_str].append({
            'id': t['id'],
            'direction': t['direction'],
            'truck_type': t['truck_type'],
            'status': t['status'],
            'origin_short': origin_short,
            'dest_short': dest_short,
            'summary': summary,
            'job_count': t['job_count'] or 0,
            'carrier_name': t['carrier_name'] or t['carrier_name'] or 'Unknown'
        })
    
    # Build calendar weeks
    today_str = today.strftime('%Y-%m-%d')
    calendar_weeks = []
    
    for week in month_days:
        week_data = []
        for day in week:
            day_str = day.strftime('%Y-%m-%d')
            week_data.append({
                'day': day.day,
                'date': day_str,
                'is_today': day_str == today_str,
                'in_month': day.month == month,
                'trucks': trucks_by_date.get(day_str, [])
            })
        calendar_weeks.append(week_data)
    
    # Upcoming shipments (next 7 days)
    week_end = (today + timedelta(days=7)).strftime('%Y-%m-%d')
    today_fmt = today.strftime('%Y-%m-%d')
    
    upcoming_inbound = conn.execute('''
        SELECT t.*, c.name as carrier_name,
               (SELECT COUNT(*) FROM truck_jobs WHERE truck_id = t.id) as job_count
        FROM scheduled_trucks t
        LEFT JOIN carriers c ON t.carrier_id = c.id
        WHERE t.direction = 'inbound' AND t.scheduled_date BETWEEN ? AND ?
        AND t.status NOT IN ('complete', 'cancelled')
        ORDER BY t.scheduled_date, t.time_window
        LIMIT 5
    ''', (today_fmt, week_end)).fetchall()
    
    upcoming_outbound = conn.execute('''
        SELECT t.*, c.name as carrier_name,
               (SELECT COUNT(*) FROM truck_jobs WHERE truck_id = t.id) as job_count
        FROM scheduled_trucks t
        LEFT JOIN carriers c ON t.carrier_id = c.id
        WHERE t.direction = 'outbound' AND t.scheduled_date BETWEEN ? AND ?
        AND t.status NOT IN ('complete', 'cancelled')
        ORDER BY t.scheduled_date, t.time_window
        LIMIT 5
    ''', (today_fmt, week_end)).fetchall()
    
    conn.close()
    
    return render_template('shipping_calendar.html',
                          year=year,
                          month=month,
                          month_name=month_name,
                          prev_month=prev_month,
                          next_month=next_month,
                          calendar_weeks=calendar_weeks,
                          upcoming_inbound=upcoming_inbound,
                          upcoming_outbound=upcoming_outbound)


# ============== Error Handlers ==============

@app.errorhandler(404)
def not_found(e):
    return render_template('error.html', error='Page not found', code=404), 404


@app.errorhandler(500)
def server_error(e):
    return render_template('error.html', error='Server error', code=500), 500


# ============== Main ==============

if __name__ == '__main__':
    init_db()
    print("\n" + "="*50)
    print("LaX Fabricating Scheduler")
    print("DEMO READY - CEO Presentation")
    print("="*50)
    print("Default login: username='admin', password='admin123'")
    print("Access at: http://localhost:5000")
    print("="*50 + "\n")
    app.run(host='0.0.0.0', port=5000, debug=True)
