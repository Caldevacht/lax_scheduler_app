"""
LaX Fabricating Scheduler - Database Models
"""
import sqlite3
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config, WORKCENTERS, DEFAULT_PRIORITY

def get_db(db_path=None):
    """Get database connection"""
    if db_path is None:
        db_path = Config.DATABASE
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def now_iso():
    """Current timestamp in ISO format"""
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')

def init_db():
    """Initialize database with all tables"""
    import os
    os.makedirs(os.path.dirname(Config.DATABASE), exist_ok=True)
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    
    # Create new structured file storage directories
    os.makedirs(Config.FILE_STORAGE_ROOT, exist_ok=True)
    os.makedirs(Config.JOB_FILES_FOLDER, exist_ok=True)
    os.makedirs(Config.TRUCK_FILES_FOLDER, exist_ok=True)
    os.makedirs(Config.GENERAL_FILES_FOLDER, exist_ok=True)
    
    conn = get_db()
    c = conn.cursor()
    
    # Users table
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id TEXT UNIQUE,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            first_name TEXT NOT NULL,
            last_name TEXT NOT NULL,
            email TEXT,
            role TEXT NOT NULL DEFAULT 'worker',
            location TEXT DEFAULT 'SG',
            active INTEGER DEFAULT 1,
            created_at TEXT,
            last_login TEXT
        )
    ''')
    
    # User workcenter assignments (for workers)
    c.execute('''
        CREATE TABLE IF NOT EXISTS user_workcenters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            workcenter_name TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(user_id, workcenter_name)
        )
    ''')
    
    # Jobs table
    c.execute('''
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            number TEXT NOT NULL,
            addendum TEXT DEFAULT '',
            description TEXT,
            customer_name TEXT,
            customer_po TEXT,
            internal_po TEXT,
            location TEXT DEFAULT 'SG',
            original_ship_date TEXT,
            current_ship_date TEXT,
            priority INTEGER DEFAULT 5,
            hold_status INTEGER DEFAULT 0,
            hold_reason TEXT,
            hold_reason_custom TEXT,
            hold_by TEXT,
            hold_date TEXT,
            hold_workcenter TEXT,
            blueprint_status TEXT DEFAULT 'bid',
            bid_status TEXT DEFAULT 'pre_bid',
            released_to_production INTEGER DEFAULT 0,
            released_by TEXT,
            released_at TEXT,
            material_received INTEGER DEFAULT 0,
            material_received_by TEXT,
            material_received_at TEXT,
            is_draft INTEGER DEFAULT 0,
            draft_submitted_by TEXT,
            draft_submitted_at TEXT,
            approved_by TEXT,
            approved_at TEXT,
            archived INTEGER DEFAULT 0,
            created_at TEXT,
            created_by TEXT,
            UNIQUE(number, addendum)
        )
    ''')
    
    # Job workcenters (which workcenters are assigned to each job)
    c.execute('''
        CREATE TABLE IF NOT EXISTS job_workcenters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            workcenter_name TEXT NOT NULL,
            status INTEGER DEFAULT 0,
            priority_override INTEGER,
            fab_sub_status TEXT,
            start_timestamp TEXT,
            finish_timestamp TEXT,
            elapsed_time TEXT,
            started_by TEXT,
            finished_by TEXT,
            hold_status INTEGER DEFAULT 0,
            hold_reason TEXT,
            hold_reason_custom TEXT,
            hold_by TEXT,
            hold_date TEXT,
            is_required INTEGER DEFAULT 1,
            depends_on_programming INTEGER DEFAULT 0,
            location TEXT DEFAULT 'SG',
            FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
            UNIQUE(job_id, workcenter_name)
        )
    ''')
    
    # Notes
    c.execute('''
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            workcenter_name TEXT DEFAULT '',
            text TEXT NOT NULL,
            timestamp TEXT,
            user_id INTEGER,
            user_name TEXT,
            note_type TEXT DEFAULT 'general',
            highlight_workcenter TEXT DEFAULT '',
            resolved INTEGER DEFAULT 0,
            resolved_by TEXT,
            resolved_at TEXT,
            parent_note_id INTEGER,
            attachment_path TEXT,
            FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE
        )
    ''')
    
    # Customer contact log
    c.execute('''
        CREATE TABLE IF NOT EXISTS customer_contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            contact_date TEXT,
            contact_time TEXT,
            customer_contact_name TEXT,
            employee_name TEXT,
            employee_id INTEGER,
            notes TEXT,
            created_at TEXT,
            FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE
        )
    ''')
    
    # Audit log
    c.execute('''
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER,
            action TEXT NOT NULL,
            details TEXT,
            timestamp TEXT,
            user_id INTEGER,
            user_name TEXT
        )
    ''')
    
    # Vendors (for future shipping/galvanizing)
    c.execute('''
        CREATE TABLE IF NOT EXISTS vendors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            vendor_type TEXT,
            phone TEXT,
            email TEXT,
            website TEXT,
            notes TEXT,
            active INTEGER DEFAULT 1,
            created_at TEXT
        )
    ''')
    
    # Vendor addresses
    c.execute('''
        CREATE TABLE IF NOT EXISTS vendor_addresses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vendor_id INTEGER NOT NULL,
            address_name TEXT,
            street TEXT,
            city TEXT,
            state TEXT,
            zip TEXT,
            is_default INTEGER DEFAULT 0,
            FOREIGN KEY (vendor_id) REFERENCES vendors(id) ON DELETE CASCADE
        )
    ''')
    
    # Carriers / Trucking companies (expanded to track all shipping entities)
    c.execute('''
        CREATE TABLE IF NOT EXISTS carriers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            carrier_type TEXT,
            entity_type TEXT DEFAULT 'private_company',
            phone TEXT,
            email TEXT,
            address TEXT,
            notes TEXT,
            use_count INTEGER DEFAULT 0,
            active INTEGER DEFAULT 1,
            created_at TEXT
        )
    ''')
    
    # Add entity_type and use_count columns if they don't exist (migration)
    try:
        c.execute('ALTER TABLE carriers ADD COLUMN entity_type TEXT DEFAULT "private_company"')
    except sqlite3.OperationalError:
        pass  # Column already exists
    try:
        c.execute('ALTER TABLE carriers ADD COLUMN use_count INTEGER DEFAULT 0')
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    # Contacts (for vendors and carriers)
    c.execute('''
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            parent_type TEXT NOT NULL,
            parent_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            title TEXT,
            phone TEXT,
            cell TEXT,
            email TEXT,
            fax TEXT,
            is_primary INTEGER DEFAULT 0,
            notes TEXT,
            created_at TEXT
        )
    ''')
    
    # Scheduled Trucks - main truck scheduling record
    c.execute('''
        CREATE TABLE IF NOT EXISTS scheduled_trucks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            truck_type TEXT NOT NULL,
            direction TEXT NOT NULL,
            carrier_type TEXT,
            carrier_id INTEGER,
            carrier_name TEXT,
            galvanizer_vendor_id INTEGER,
            scheduled_date TEXT NOT NULL,
            time_window TEXT,
            estimated_time TEXT,
            status TEXT DEFAULT 'scheduled',
            notes TEXT,
            created_by TEXT,
            created_at TEXT,
            updated_at TEXT,
            FOREIGN KEY (carrier_id) REFERENCES carriers(id),
            FOREIGN KEY (galvanizer_vendor_id) REFERENCES vendors(id)
        )
    ''')
    
    # Truck Stops - each stop in the truck's journey
    c.execute('''
        CREATE TABLE IF NOT EXISTS truck_stops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            truck_id INTEGER NOT NULL,
            stop_order INTEGER NOT NULL,
            location_type TEXT NOT NULL,
            location_name TEXT,
            action TEXT NOT NULL,
            expected_date TEXT,
            time_window TEXT,
            estimated_time TEXT,
            actual_arrival TEXT,
            actual_departure TEXT,
            status TEXT DEFAULT 'pending',
            notes TEXT,
            FOREIGN KEY (truck_id) REFERENCES scheduled_trucks(id) ON DELETE CASCADE
        )
    ''')
    
    # Truck Jobs - links jobs to trucks with pickup/dropoff info
    c.execute('''
        CREATE TABLE IF NOT EXISTS truck_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            truck_id INTEGER NOT NULL,
            job_id INTEGER NOT NULL,
            pickup_stop_id INTEGER,
            dropoff_stop_id INTEGER,
            notes TEXT,
            FOREIGN KEY (truck_id) REFERENCES scheduled_trucks(id) ON DELETE CASCADE,
            FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
            FOREIGN KEY (pickup_stop_id) REFERENCES truck_stops(id) ON DELETE SET NULL,
            FOREIGN KEY (dropoff_stop_id) REFERENCES truck_stops(id) ON DELETE SET NULL
        )
    ''')
    
    # Bills of Lading
    c.execute('''
        CREATE TABLE IF NOT EXISTS bills_of_lading (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bol_number TEXT NOT NULL,
            shipment_type TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            order_date TEXT,
            ship_date TEXT,
            received_date TEXT,
            expected_return TEXT,
            carrier_id INTEGER,
            vendor_id INTEGER,
            truck_id INTEGER,
            destination TEXT,
            transfer_to TEXT,
            weight REAL,
            notes TEXT,
            attachment_path TEXT,
            entered_stock INTEGER DEFAULT 0,
            entered_stock_by TEXT,
            entered_stock_date TEXT,
            created_by TEXT,
            created_at TEXT,
            FOREIGN KEY (carrier_id) REFERENCES carriers(id),
            FOREIGN KEY (vendor_id) REFERENCES vendors(id),
            FOREIGN KEY (truck_id) REFERENCES scheduled_trucks(id)
        )
    ''')
    
    # Add truck_id column if it doesn't exist (migration)
    try:
        c.execute('ALTER TABLE bills_of_lading ADD COLUMN truck_id INTEGER')
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    # BoL to Jobs junction table
    c.execute('''
        CREATE TABLE IF NOT EXISTS bol_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bol_id INTEGER NOT NULL,
            job_id INTEGER NOT NULL,
            FOREIGN KEY (bol_id) REFERENCES bills_of_lading(id) ON DELETE CASCADE,
            FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
            UNIQUE(bol_id, job_id)
        )
    ''')
    
    # Galvanizing tracking
    c.execute('''
        CREATE TABLE IF NOT EXISTS galvanizing (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            vendor_id INTEGER,
            carrier_id INTEGER,
            bol_number TEXT,
            status TEXT DEFAULT 'ready',
            shipped_date TEXT,
            expected_return TEXT,
            received_date TEXT,
            received_by TEXT,
            condition TEXT,
            weight REAL,
            notes TEXT,
            created_by TEXT,
            created_at TEXT,
            FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
            FOREIGN KEY (vendor_id) REFERENCES vendors(id),
            FOREIGN KEY (carrier_id) REFERENCES carriers(id)
        )
    ''')
    
    # Heat numbers
    c.execute('''
        CREATE TABLE IF NOT EXISTS heat_numbers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            heat_number TEXT NOT NULL,
            material_description TEXT,
            job_id INTEGER,
            bol_id INTEGER,
            vendor_id INTEGER,
            weight REAL,
            country_of_origin TEXT DEFAULT 'USA',
            mill_cert_path TEXT,
            created_by TEXT,
            created_at TEXT,
            updated_at TEXT,
            FOREIGN KEY (job_id) REFERENCES jobs(id),
            FOREIGN KEY (bol_id) REFERENCES bills_of_lading(id),
            FOREIGN KEY (vendor_id) REFERENCES vendors(id)
        )
    ''')
    
    # Heat number change history
    c.execute('''
        CREATE TABLE IF NOT EXISTS heat_number_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            heat_number_id INTEGER NOT NULL,
            old_heat_number TEXT,
            new_heat_number TEXT,
            old_job_id INTEGER,
            new_job_id INTEGER,
            old_mill_cert TEXT,
            new_mill_cert TEXT,
            change_reason TEXT,
            change_notes TEXT,
            changed_by TEXT,
            changed_at TEXT,
            FOREIGN KEY (heat_number_id) REFERENCES heat_numbers(id) ON DELETE CASCADE
        )
    ''')
    
    # TV Display configurations
    c.execute('''
        CREATE TABLE IF NOT EXISTS tv_displays (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            display_type TEXT DEFAULT 'overview',
            workcenters TEXT DEFAULT '[]',
            location_filter TEXT DEFAULT 'All',
            created_at TEXT
        )
    ''')
    
    # File Attachments - universal file system
    c.execute('''
        CREATE TABLE IF NOT EXISTS file_attachments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            original_filename TEXT NOT NULL,
            file_type TEXT,
            file_size INTEGER,
            category TEXT,
            photo_stage TEXT,
            file_purpose TEXT,
            job_id INTEGER,
            workcenter_name TEXT,
            target_workcenter TEXT,
            note_id INTEGER,
            bol_id INTEGER,
            truck_id INTEGER,
            description TEXT,
            uploaded_by TEXT,
            uploaded_at TEXT,
            FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
            FOREIGN KEY (note_id) REFERENCES notes(id) ON DELETE CASCADE,
            FOREIGN KEY (bol_id) REFERENCES bills_of_lading(id) ON DELETE CASCADE,
            FOREIGN KEY (truck_id) REFERENCES scheduled_trucks(id) ON DELETE CASCADE
        )
    ''')
    
    # Add truck_id and file_purpose columns if they don't exist (migration)
    try:
        c.execute('ALTER TABLE file_attachments ADD COLUMN truck_id INTEGER')
    except sqlite3.OperationalError:
        pass  # Column already exists
    try:
        c.execute('ALTER TABLE file_attachments ADD COLUMN file_purpose TEXT')
    except sqlite3.OperationalError:
        pass  # Column already exists
    try:
        c.execute('ALTER TABLE file_attachments ADD COLUMN storage_path TEXT')
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    # File Links - links files across jobs/trucks for shared documents
    c.execute('''
        CREATE TABLE IF NOT EXISTS file_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id INTEGER NOT NULL,
            link_type TEXT NOT NULL,
            link_id INTEGER NOT NULL,
            link_reason TEXT,
            auto_linked INTEGER DEFAULT 0,
            created_at TEXT,
            created_by TEXT,
            FOREIGN KEY (file_id) REFERENCES file_attachments(id) ON DELETE CASCADE
        )
    ''')
    
    # Purchase Orders
    c.execute('''
        CREATE TABLE IF NOT EXISTS purchase_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            po_number TEXT NOT NULL UNIQUE,
            job_id INTEGER,
            vendor_id INTEGER,
            vendor_name TEXT,
            status TEXT DEFAULT 'draft',
            order_date TEXT,
            expected_date TEXT,
            notes TEXT,
            total_amount REAL DEFAULT 0,
            created_by TEXT,
            created_at TEXT,
            FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE SET NULL,
            FOREIGN KEY (vendor_id) REFERENCES vendors(id) ON DELETE SET NULL
        )
    ''')
    
    # Purchase Order Line Items
    c.execute('''
        CREATE TABLE IF NOT EXISTS po_line_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            po_id INTEGER NOT NULL,
            item_number INTEGER DEFAULT 1,
            category TEXT DEFAULT 'misc',
            description TEXT NOT NULL,
            quantity_ordered REAL DEFAULT 0,
            quantity_received REAL DEFAULT 0,
            unit TEXT DEFAULT 'ea',
            unit_price REAL DEFAULT 0,
            status TEXT DEFAULT 'pending',
            heat_number TEXT,
            notes TEXT,
            last_updated TEXT,
            FOREIGN KEY (po_id) REFERENCES purchase_orders(id) ON DELETE CASCADE
        )
    ''')
    
    # Purchase Order Receipts (for partial deliveries)
    c.execute('''
        CREATE TABLE IF NOT EXISTS po_receipts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            po_id INTEGER NOT NULL,
            line_item_id INTEGER,
            quantity_received REAL DEFAULT 0,
            receipt_date TEXT,
            received_by TEXT,
            packing_slip TEXT,
            notes TEXT,
            created_at TEXT,
            FOREIGN KEY (po_id) REFERENCES purchase_orders(id) ON DELETE CASCADE,
            FOREIGN KEY (line_item_id) REFERENCES po_line_items(id) ON DELETE CASCADE
        )
    ''')
    
    # Notifications
    c.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            type TEXT NOT NULL,
            title TEXT NOT NULL,
            message TEXT,
            link TEXT,
            job_id INTEGER,
            is_read INTEGER DEFAULT 0,
            created_at TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE SET NULL
        )
    ''')
    
    # User Notification Preferences
    c.execute('''
        CREATE TABLE IF NOT EXISTS notification_preferences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER UNIQUE,
            email_enabled INTEGER DEFAULT 1,
            email_job_assigned INTEGER DEFAULT 1,
            email_hold_placed INTEGER DEFAULT 1,
            email_hold_released INTEGER DEFAULT 1,
            email_job_completed INTEGER DEFAULT 1,
            email_po_received INTEGER DEFAULT 1,
            email_mention INTEGER DEFAULT 1,
            inapp_enabled INTEGER DEFAULT 1,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    ''')
    
    # Create default admin user if no users exist
    existing_users = c.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    if existing_users == 0:
        admin_hash = generate_password_hash('admin123')
        c.execute('''
            INSERT INTO users (employee_id, username, password_hash, first_name, last_name, role, location, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', ('ADMIN001', 'admin', admin_hash, 'System', 'Administrator', 'admin', 'SG', now_iso()))
        print("Default admin user created: username='admin', password='admin123'")
    
    # Create default galvanizing vendors
    existing_vendors = c.execute('SELECT COUNT(*) FROM vendors').fetchone()[0]
    if existing_vendors == 0:
        c.execute("INSERT INTO vendors (name, vendor_type, created_at) VALUES (?, ?, ?)", 
                  ('AZZ', 'galvanizer', now_iso()))
        c.execute("INSERT INTO vendors (name, vendor_type, created_at) VALUES (?, ?, ?)", 
                  ('Zinkpower', 'galvanizer', now_iso()))
        print("Default galvanizing vendors created")
    
    conn.commit()
    conn.close()
    print("Database initialized successfully.")


class User:
    """User model helper class"""
    
    @staticmethod
    def get_by_id(user_id):
        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
        conn.close()
        return user
    
    @staticmethod
    def get_by_username(username):
        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE username = ? AND active = 1', (username,)).fetchone()
        conn.close()
        return user
    
    @staticmethod
    def verify_password(user, password):
        return check_password_hash(user['password_hash'], password)
    
    @staticmethod
    def create(employee_id, username, password, first_name, last_name, role, location):
        conn = get_db()
        password_hash = generate_password_hash(password)
        try:
            conn.execute('''
                INSERT INTO users (employee_id, username, password_hash, first_name, last_name, role, location, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (employee_id, username, password_hash, first_name, last_name, role, location, now_iso()))
            conn.commit()
            user_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
            conn.close()
            return user_id
        except sqlite3.IntegrityError:
            conn.close()
            return None
    
    @staticmethod
    def get_assigned_workcenters(user_id):
        conn = get_db()
        workcenters = conn.execute(
            'SELECT workcenter_name FROM user_workcenters WHERE user_id = ?', 
            (user_id,)
        ).fetchall()
        conn.close()
        return [w['workcenter_name'] for w in workcenters]
    
    @staticmethod
    def set_assigned_workcenters(user_id, workcenter_list):
        conn = get_db()
        conn.execute('DELETE FROM user_workcenters WHERE user_id = ?', (user_id,))
        for wc in workcenter_list:
            conn.execute('INSERT INTO user_workcenters (user_id, workcenter_name) VALUES (?, ?)', (user_id, wc))
        conn.commit()
        conn.close()
    
    @staticmethod
    def update_last_login(user_id):
        conn = get_db()
        conn.execute('UPDATE users SET last_login = ? WHERE id = ?', (now_iso(), user_id))
        conn.commit()
        conn.close()
    
    @staticmethod
    def can_edit_workcenter(user, workcenter_name):
        """Check if user can edit a specific workcenter"""
        if user['role'] in ('admin', 'foreman', 'manager', 'management'):
            return True
        # Workers can only edit assigned workcenters
        assigned = User.get_assigned_workcenters(user['id'])
        return workcenter_name in assigned
    
    @staticmethod
    def get_role_level(role):
        """Get numeric level for role comparison"""
        levels = {
            'admin': 7,
            'foreman': 6,
            'estimator': 5,
            'project_manager': 4,
            'office': 3,
            'shop_supervisor': 3,
            # Legacy role mappings for backward compatibility
            'management': 5,  # maps to estimator level
            'manager': 4,     # maps to project_manager level
            'worker': 1
        }
        return levels.get(role, 0)


class Job:
    """Job model helper class"""
    
    @staticmethod
    def get_by_id(job_id):
        conn = get_db()
        job = conn.execute('SELECT * FROM jobs WHERE id = ?', (job_id,)).fetchone()
        conn.close()
        return job
    
    @staticmethod
    def get_all(include_archived=False, location_filter='All'):
        conn = get_db()
        if include_archived:
            if location_filter == 'All':
                jobs = conn.execute('''
                    SELECT * FROM jobs ORDER BY hold_status DESC, priority DESC, current_ship_date ASC
                ''').fetchall()
            else:
                jobs = conn.execute('''
                    SELECT * FROM jobs WHERE location = ? OR location = 'SG+WW'
                    ORDER BY hold_status DESC, priority DESC, current_ship_date ASC
                ''', (location_filter,)).fetchall()
        else:
            if location_filter == 'All':
                jobs = conn.execute('''
                    SELECT * FROM jobs WHERE archived = 0 
                    ORDER BY hold_status DESC, priority DESC, current_ship_date ASC
                ''').fetchall()
            else:
                jobs = conn.execute('''
                    SELECT * FROM jobs WHERE archived = 0 AND (location = ? OR location = 'SG+WW')
                    ORDER BY hold_status DESC, priority DESC, current_ship_date ASC
                ''', (location_filter,)).fetchall()
        conn.close()
        return jobs
    
    @staticmethod
    def get_active_jobs(location_filter='All'):
        """Get non-archived, non-held jobs"""
        conn = get_db()
        if location_filter == 'All':
            jobs = conn.execute('''
                SELECT * FROM jobs WHERE archived = 0 AND hold_status = 0
                ORDER BY priority DESC, current_ship_date ASC
            ''').fetchall()
        else:
            jobs = conn.execute('''
                SELECT * FROM jobs WHERE archived = 0 AND hold_status = 0 
                AND (location = ? OR location = 'SG+WW')
                ORDER BY priority DESC, current_ship_date ASC
            ''', (location_filter,)).fetchall()
        conn.close()
        return jobs
    
    @staticmethod
    def get_held_jobs(location_filter='All'):
        """Get jobs on hold"""
        conn = get_db()
        if location_filter == 'All':
            jobs = conn.execute('''
                SELECT * FROM jobs WHERE archived = 0 AND hold_status = 1
                ORDER BY priority DESC, current_ship_date ASC
            ''').fetchall()
        else:
            jobs = conn.execute('''
                SELECT * FROM jobs WHERE archived = 0 AND hold_status = 1
                AND (location = ? OR location = 'SG+WW')
                ORDER BY priority DESC, current_ship_date ASC
            ''', (location_filter,)).fetchall()
        conn.close()
        return jobs
    
    @staticmethod
    def search(query):
        """Search jobs by number, customer PO, internal PO, or description"""
        conn = get_db()
        search_term = f'%{query}%'
        jobs = conn.execute('''
            SELECT * FROM jobs WHERE 
            (number || addendum LIKE ? OR customer_po LIKE ? OR internal_po LIKE ? OR description LIKE ?)
            AND archived = 0
            ORDER BY priority DESC, current_ship_date ASC
        ''', (search_term, search_term, search_term, search_term)).fetchall()
        conn.close()
        return jobs
    
    @staticmethod
    def create(data, created_by):
        conn = get_db()
        try:
            conn.execute('''
                INSERT INTO jobs (number, addendum, description, customer_name, customer_po, internal_po,
                                  location, original_ship_date, current_ship_date, priority, 
                                  blueprint_status, is_draft, draft_submitted_by, draft_submitted_at,
                                  created_at, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                data['number'], data.get('addendum', ''), data.get('description', ''),
                data.get('customer_name', ''), data.get('customer_po', ''), data.get('internal_po', ''),
                data.get('location', 'SG'), data.get('ship_date', ''), data.get('ship_date', ''),
                data.get('priority', DEFAULT_PRIORITY), data.get('blueprint_status', 'none'),
                data.get('is_draft', 0), 
                created_by if data.get('is_draft') else None,
                now_iso() if data.get('is_draft') else None,
                now_iso(), created_by
            ))
            conn.commit()
            job_id = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
            conn.close()
            return job_id
        except sqlite3.IntegrityError:
            conn.close()
            return None
    
    @staticmethod
    def get_workcenters(job_id):
        conn = get_db()
        workcenters = conn.execute('''
            SELECT * FROM job_workcenters WHERE job_id = ? ORDER BY id
        ''', (job_id,)).fetchall()
        conn.close()
        return workcenters
    
    @staticmethod
    def set_workcenters(job_id, workcenter_list, programming_dependent=None):
        """Set workcenters for a job, marking programming dependencies"""
        if programming_dependent is None:
            programming_dependent = []
        conn = get_db()
        # Remove workcenters not in new list
        conn.execute('DELETE FROM job_workcenters WHERE job_id = ?', (job_id,))
        # Add new workcenters
        for wc in workcenter_list:
            depends_on_prog = 1 if wc in programming_dependent else 0
            conn.execute('''
                INSERT INTO job_workcenters (job_id, workcenter_name, status, depends_on_programming) 
                VALUES (?, ?, 0, ?)
            ''', (job_id, wc, depends_on_prog))
        conn.commit()
        conn.close()
    
    @staticmethod
    def get_workcenter_status(job_id, workcenter_name):
        conn = get_db()
        status = conn.execute('''
            SELECT * FROM job_workcenters WHERE job_id = ? AND workcenter_name = ?
        ''', (job_id, workcenter_name)).fetchone()
        conn.close()
        return status
    
    @staticmethod
    def update_workcenter_status(job_id, workcenter_name, new_status, user_name):
        conn = get_db()
        current = conn.execute('''
            SELECT * FROM job_workcenters WHERE job_id = ? AND workcenter_name = ?
        ''', (job_id, workcenter_name)).fetchone()
        
        if new_status == 1:  # Starting
            conn.execute('''
                UPDATE job_workcenters SET status = 1, start_timestamp = ?, started_by = ?
                WHERE job_id = ? AND workcenter_name = ?
            ''', (now_iso(), user_name, job_id, workcenter_name))
        elif new_status == 2:  # Completing
            start_time = current['start_timestamp'] if current else now_iso()
            if start_time:
                start_dt = datetime.strptime(start_time, '%Y-%m-%d %H:%M:%S')
                elapsed = str(datetime.now() - start_dt).split('.')[0]
            else:
                elapsed = '0:00:00'
            conn.execute('''
                UPDATE job_workcenters SET status = 2, finish_timestamp = ?, elapsed_time = ?, finished_by = ?
                WHERE job_id = ? AND workcenter_name = ?
            ''', (now_iso(), elapsed, user_name, job_id, workcenter_name))
        elif new_status == 0:  # Resetting
            conn.execute('''
                UPDATE job_workcenters SET status = 0, start_timestamp = NULL, finish_timestamp = NULL, 
                elapsed_time = NULL, started_by = NULL, finished_by = NULL
                WHERE job_id = ? AND workcenter_name = ?
            ''', (job_id, workcenter_name))
        
        conn.commit()
        conn.close()
    
    @staticmethod
    def set_hold(job_id, hold_reason, custom_reason, user_name):
        conn = get_db()
        conn.execute('''
            UPDATE jobs SET hold_status = 1, hold_reason = ?, hold_reason_custom = ?, 
            hold_by = ?, hold_date = ? WHERE id = ?
        ''', (hold_reason, custom_reason, user_name, now_iso(), job_id))
        conn.commit()
        conn.close()
    
    @staticmethod
    def release_hold(job_id):
        conn = get_db()
        conn.execute('''
            UPDATE jobs SET hold_status = 0, hold_reason = NULL, hold_reason_custom = NULL,
            hold_by = NULL, hold_date = NULL WHERE id = ?
        ''', (job_id,))
        conn.commit()
        conn.close()


class Note:
    """Note model helper class"""
    
    @staticmethod
    def get_for_job(job_id):
        conn = get_db()
        notes = conn.execute('''
            SELECT * FROM notes WHERE job_id = ? ORDER BY timestamp DESC
        ''', (job_id,)).fetchall()
        conn.close()
        return notes
    
    @staticmethod
    def get_for_workcenter(job_id, workcenter_name):
        conn = get_db()
        notes = conn.execute('''
            SELECT * FROM notes WHERE job_id = ? AND (workcenter_name = ? OR workcenter_name = '')
            ORDER BY timestamp DESC
        ''', (job_id, workcenter_name)).fetchall()
        conn.close()
        return notes
    
    @staticmethod
    def create(job_id, text, user_id, user_name, workcenter_name='', note_type='general', highlight='', attachment=None):
        conn = get_db()
        conn.execute('''
            INSERT INTO notes (job_id, workcenter_name, text, timestamp, user_id, user_name, 
                               note_type, highlight_workcenter, attachment_path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (job_id, workcenter_name, text, now_iso(), user_id, user_name, note_type, highlight, attachment))
        conn.commit()
        conn.close()
    
    @staticmethod
    def resolve(note_id, user_name):
        conn = get_db()
        conn.execute('''
            UPDATE notes SET resolved = 1, resolved_by = ?, resolved_at = ? WHERE id = ?
        ''', (user_name, now_iso(), note_id))
        conn.commit()
        conn.close()


def log_audit(job_id, action, details, user_id, user_name):
    """Log an audit entry"""
    conn = get_db()
    conn.execute('''
        INSERT INTO audit_log (job_id, action, details, timestamp, user_id, user_name)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (job_id, action, details, now_iso(), user_id, user_name))
    conn.commit()
    conn.close()


class ScheduledTruck:
    """Scheduled Truck model helper class"""
    
    # Truck types
    TYPES = [
        ('material_delivery', 'Material Delivery'),
        ('inter_site', 'Inter-site Transfer'),
        ('galvanizing', 'Galvanizing'),
        ('customer_delivery', 'Customer Delivery')
    ]
    
    # Carrier/entity types
    CARRIER_TYPES = [
        ('customer', 'Customer'),
        ('private_company', 'Private Shipping Company'),
        ('private_trucker', 'Private Trucker'),
        ('vendor', 'Vendor'),
        ('galvanizer', 'Galvanizer'),
        ('lax_internal', 'LaX Internal (Company Vehicle)')
    ]
    
    # Time windows
    TIME_WINDOWS = [
        ('morning', 'Morning (6am - 12pm)'),
        ('afternoon', 'Afternoon (12pm - 5pm)'),
        ('evening', 'Evening (5pm - 9pm)'),
        ('overnight', 'Overnight/Early (9pm - 6am)')
    ]
    
    # Truck statuses
    STATUSES = [
        ('scheduled', 'Scheduled'),
        ('expected_arrival', 'Expected Arrival'),
        ('loading_unloading', 'Loading/Unloading'),
        ('complete', 'Complete'),
        ('cancelled', 'Cancelled')
    ]
    
    # Stop location types
    LOCATION_TYPES = [
        ('site_sg', 'Site - Spring Grove, MN'),
        ('site_ww', 'Site - Westby, WI'),
        ('galvanizer', 'Galvanizer'),
        ('customer', 'Customer'),
        ('vendor', 'Vendor')
    ]
    
    # Stop actions
    STOP_ACTIONS = [
        ('pickup', 'Pickup'),
        ('dropoff', 'Dropoff'),
        ('both', 'Pickup & Dropoff')
    ]
    
    # Stop statuses
    STOP_STATUSES = [
        ('pending', 'Pending'),
        ('arrived', 'Arrived'),
        ('loading_unloading', 'Loading/Unloading'),
        ('complete', 'Complete')
    ]
    
    # File purposes for truck-related files
    FILE_PURPOSES = [
        ('bol', 'Bill of Lading'),
        ('manifest', 'Shipping Manifest'),
        ('mill_cert', 'Mill Certificate'),
        ('galv_cert', 'Galvanizing Certificate'),
        ('paint_cert', 'Paint Certificate'),
        ('packing_slip', 'Packing Slip'),
        ('other', 'Other')
    ]
    
    @staticmethod
    def get_by_id(truck_id):
        """Get a scheduled truck by ID"""
        conn = get_db()
        truck = conn.execute('SELECT * FROM scheduled_trucks WHERE id = ?', (truck_id,)).fetchone()
        conn.close()
        return truck
    
    @staticmethod
    def get_all(status_filter=None, date_from=None, date_to=None, truck_type=None, direction=None):
        """Get scheduled trucks with optional filters"""
        conn = get_db()
        query = 'SELECT * FROM scheduled_trucks WHERE 1=1'
        params = []
        
        if status_filter:
            query += ' AND status = ?'
            params.append(status_filter)
        
        if date_from:
            query += ' AND scheduled_date >= ?'
            params.append(date_from)
        
        if date_to:
            query += ' AND scheduled_date <= ?'
            params.append(date_to)
        
        if truck_type:
            query += ' AND truck_type = ?'
            params.append(truck_type)
        
        if direction:
            query += ' AND direction = ?'
            params.append(direction)
        
        query += ' ORDER BY scheduled_date ASC, time_window ASC'
        
        trucks = conn.execute(query, params).fetchall()
        conn.close()
        return trucks
    
    @staticmethod
    def get_upcoming(days=7):
        """Get trucks scheduled in the next N days"""
        conn = get_db()
        trucks = conn.execute('''
            SELECT * FROM scheduled_trucks 
            WHERE scheduled_date >= date('now') 
            AND scheduled_date <= date('now', '+' || ? || ' days')
            AND status NOT IN ('complete', 'cancelled')
            ORDER BY scheduled_date ASC, time_window ASC
        ''', (days,)).fetchall()
        conn.close()
        return trucks
    
    @staticmethod
    def get_for_date(date_str):
        """Get all trucks for a specific date"""
        conn = get_db()
        trucks = conn.execute('''
            SELECT * FROM scheduled_trucks 
            WHERE scheduled_date = ?
            ORDER BY time_window ASC, estimated_time ASC
        ''', (date_str,)).fetchall()
        conn.close()
        return trucks
    
    @staticmethod
    def create(data, created_by):
        """Create a new scheduled truck"""
        conn = get_db()
        cursor = conn.execute('''
            INSERT INTO scheduled_trucks 
            (truck_type, direction, carrier_type, carrier_id, carrier_name, 
             galvanizer_vendor_id, scheduled_date, time_window, estimated_time, 
             status, notes, created_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'scheduled', ?, ?, ?, ?)
        ''', (
            data['truck_type'],
            data['direction'],
            data.get('carrier_type'),
            data.get('carrier_id'),
            data.get('carrier_name'),
            data.get('galvanizer_vendor_id'),
            data['scheduled_date'],
            data.get('time_window'),
            data.get('estimated_time'),
            data.get('notes'),
            created_by,
            now_iso(),
            now_iso()
        ))
        truck_id = cursor.lastrowid
        
        # Increment carrier use count if carrier_id provided
        if data.get('carrier_id'):
            conn.execute('UPDATE carriers SET use_count = use_count + 1 WHERE id = ?', 
                        (data['carrier_id'],))
        
        conn.commit()
        conn.close()
        return truck_id
    
    @staticmethod
    def update(truck_id, data):
        """Update a scheduled truck"""
        conn = get_db()
        conn.execute('''
            UPDATE scheduled_trucks SET
                truck_type = ?, direction = ?, carrier_type = ?, carrier_id = ?,
                carrier_name = ?, galvanizer_vendor_id = ?, scheduled_date = ?,
                time_window = ?, estimated_time = ?, notes = ?, updated_at = ?
            WHERE id = ?
        ''', (
            data['truck_type'],
            data['direction'],
            data.get('carrier_type'),
            data.get('carrier_id'),
            data.get('carrier_name'),
            data.get('galvanizer_vendor_id'),
            data['scheduled_date'],
            data.get('time_window'),
            data.get('estimated_time'),
            data.get('notes'),
            now_iso(),
            truck_id
        ))
        conn.commit()
        conn.close()
    
    @staticmethod
    def update_status(truck_id, new_status):
        """Update truck status"""
        conn = get_db()
        conn.execute('''
            UPDATE scheduled_trucks SET status = ?, updated_at = ? WHERE id = ?
        ''', (new_status, now_iso(), truck_id))
        conn.commit()
        conn.close()
    
    @staticmethod
    def delete(truck_id):
        """Delete a scheduled truck (cascades to stops and jobs)"""
        conn = get_db()
        conn.execute('DELETE FROM scheduled_trucks WHERE id = ?', (truck_id,))
        conn.commit()
        conn.close()
    
    @staticmethod
    def get_stops(truck_id):
        """Get all stops for a truck in order"""
        conn = get_db()
        stops = conn.execute('''
            SELECT * FROM truck_stops WHERE truck_id = ? ORDER BY stop_order ASC
        ''', (truck_id,)).fetchall()
        conn.close()
        return stops
    
    @staticmethod
    def add_stop(truck_id, stop_data):
        """Add a stop to a truck"""
        conn = get_db()
        cursor = conn.execute('''
            INSERT INTO truck_stops 
            (truck_id, stop_order, location_type, location_name, action,
             expected_date, time_window, estimated_time, status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
        ''', (
            truck_id,
            stop_data['stop_order'],
            stop_data['location_type'],
            stop_data.get('location_name'),
            stop_data['action'],
            stop_data.get('expected_date'),
            stop_data.get('time_window'),
            stop_data.get('estimated_time'),
            stop_data.get('notes')
        ))
        stop_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return stop_id
    
    @staticmethod
    def update_stop(stop_id, stop_data):
        """Update a truck stop"""
        conn = get_db()
        conn.execute('''
            UPDATE truck_stops SET
                stop_order = ?, location_type = ?, location_name = ?, action = ?,
                expected_date = ?, time_window = ?, estimated_time = ?, notes = ?
            WHERE id = ?
        ''', (
            stop_data['stop_order'],
            stop_data['location_type'],
            stop_data.get('location_name'),
            stop_data['action'],
            stop_data.get('expected_date'),
            stop_data.get('time_window'),
            stop_data.get('estimated_time'),
            stop_data.get('notes'),
            stop_id
        ))
        conn.commit()
        conn.close()
    
    @staticmethod
    def update_stop_status(stop_id, new_status, actual_arrival=None, actual_departure=None):
        """Update stop status and optionally record actual times"""
        conn = get_db()
        if actual_arrival:
            conn.execute('''
                UPDATE truck_stops SET status = ?, actual_arrival = ? WHERE id = ?
            ''', (new_status, actual_arrival, stop_id))
        elif actual_departure:
            conn.execute('''
                UPDATE truck_stops SET status = ?, actual_departure = ? WHERE id = ?
            ''', (new_status, actual_departure, stop_id))
        else:
            conn.execute('''
                UPDATE truck_stops SET status = ? WHERE id = ?
            ''', (new_status, stop_id))
        conn.commit()
        conn.close()
    
    @staticmethod
    def delete_stop(stop_id):
        """Delete a truck stop"""
        conn = get_db()
        conn.execute('DELETE FROM truck_stops WHERE id = ?', (stop_id,))
        conn.commit()
        conn.close()
    
    @staticmethod
    def clear_stops(truck_id):
        """Delete all stops for a truck"""
        conn = get_db()
        conn.execute('DELETE FROM truck_stops WHERE truck_id = ?', (truck_id,))
        conn.commit()
        conn.close()
    
    @staticmethod
    def get_jobs(truck_id):
        """Get all jobs associated with a truck"""
        conn = get_db()
        jobs = conn.execute('''
            SELECT tj.*, j.number, j.addendum, j.description, j.customer_name,
                   ps.location_name as pickup_location, ds.location_name as dropoff_location
            FROM truck_jobs tj
            JOIN jobs j ON tj.job_id = j.id
            LEFT JOIN truck_stops ps ON tj.pickup_stop_id = ps.id
            LEFT JOIN truck_stops ds ON tj.dropoff_stop_id = ds.id
            WHERE tj.truck_id = ?
        ''', (truck_id,)).fetchall()
        conn.close()
        return jobs
    
    @staticmethod
    def add_job(truck_id, job_id, pickup_stop_id=None, dropoff_stop_id=None, notes=None):
        """Associate a job with a truck"""
        conn = get_db()
        conn.execute('''
            INSERT INTO truck_jobs (truck_id, job_id, pickup_stop_id, dropoff_stop_id, notes)
            VALUES (?, ?, ?, ?, ?)
        ''', (truck_id, job_id, pickup_stop_id, dropoff_stop_id, notes))
        conn.commit()
        conn.close()
    
    @staticmethod
    def remove_job(truck_id, job_id):
        """Remove a job from a truck"""
        conn = get_db()
        conn.execute('DELETE FROM truck_jobs WHERE truck_id = ? AND job_id = ?', 
                    (truck_id, job_id))
        conn.commit()
        conn.close()
    
    @staticmethod
    def clear_jobs(truck_id):
        """Remove all jobs from a truck"""
        conn = get_db()
        conn.execute('DELETE FROM truck_jobs WHERE truck_id = ?', (truck_id,))
        conn.commit()
        conn.close()
    
    @staticmethod
    def get_files(truck_id):
        """Get all files attached to a truck"""
        conn = get_db()
        files = conn.execute('''
            SELECT * FROM file_attachments WHERE truck_id = ? ORDER BY uploaded_at DESC
        ''', (truck_id,)).fetchall()
        conn.close()
        return files
    
    @staticmethod
    def get_trucks_for_job(job_id):
        """Get all trucks associated with a job"""
        conn = get_db()
        trucks = conn.execute('''
            SELECT st.* FROM scheduled_trucks st
            JOIN truck_jobs tj ON st.id = tj.truck_id
            WHERE tj.job_id = ?
            ORDER BY st.scheduled_date ASC
        ''', (job_id,)).fetchall()
        conn.close()
        return trucks
    
    @staticmethod
    def get_with_details(truck_id):
        """Get truck with carrier and galvanizer details"""
        conn = get_db()
        truck = conn.execute('''
            SELECT st.*, 
                   c.name as carrier_db_name, c.phone as carrier_phone, c.email as carrier_email,
                   v.name as galvanizer_name
            FROM scheduled_trucks st
            LEFT JOIN carriers c ON st.carrier_id = c.id
            LEFT JOIN vendors v ON st.galvanizer_vendor_id = v.id
            WHERE st.id = ?
        ''', (truck_id,)).fetchone()
        conn.close()
        return truck
    
    @staticmethod
    def get_stop_summary(truck_id):
        """Get a text summary of stops for display (e.g., 'SG → WW → AZZ')"""
        stops = ScheduledTruck.get_stops(truck_id)
        if not stops:
            return ''
        
        location_abbrevs = {
            'site_sg': 'SG',
            'site_ww': 'WW',
            'galvanizer': 'Galv',
            'customer': 'Cust',
            'vendor': 'Vendor'
        }
        
        parts = []
        for stop in stops:
            if stop['location_type'] == 'galvanizer' and stop['location_name']:
                parts.append(stop['location_name'])
            elif stop['location_type'] in ('customer', 'vendor') and stop['location_name']:
                # Abbreviate long names
                name = stop['location_name']
                parts.append(name[:10] + '...' if len(name) > 10 else name)
            else:
                parts.append(location_abbrevs.get(stop['location_type'], '?'))
        
        return ' → '.join(parts)


class FileStorage:
    """File storage helper class for structured file management"""
    
    @staticmethod
    def get_job_folder(job_number, addendum=''):
        """Get the folder path for a job's files"""
        import os
        job_folder_name = f"{job_number}{addendum}" if addendum else job_number
        return os.path.join(Config.JOB_FILES_FOLDER, job_folder_name)
    
    @staticmethod
    def get_truck_folder(truck_id):
        """Get the folder path for a truck's files"""
        import os
        return os.path.join(Config.TRUCK_FILES_FOLDER, f"truck_{truck_id:05d}")
    
    @staticmethod
    def get_category_folder(base_folder, category):
        """Get the subfolder for a file category"""
        import os
        from config import FILE_CATEGORY_FOLDERS
        folder_name = FILE_CATEGORY_FOLDERS.get(category, 'other')
        return os.path.join(base_folder, folder_name)
    
    @staticmethod
    def ensure_folder_exists(folder_path):
        """Create folder if it doesn't exist"""
        import os
        os.makedirs(folder_path, exist_ok=True)
        return folder_path
    
    @staticmethod
    def save_job_file(file, job_number, job_addendum, category, original_filename):
        """
        Save a file to the job's folder structure.
        Returns (storage_path, full_path) tuple.
        """
        import os
        from werkzeug.utils import secure_filename
        
        # Build folder path
        job_folder = FileStorage.get_job_folder(job_number, job_addendum)
        category_folder = FileStorage.get_category_folder(job_folder, category)
        FileStorage.ensure_folder_exists(category_folder)
        
        # Generate unique filename
        file_ext = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else ''
        safe_name = secure_filename(original_filename.rsplit('.', 1)[0] if '.' in original_filename else original_filename)
        timestamp = now_iso().replace(' ', '_').replace(':', '-')
        new_filename = f"{timestamp}_{safe_name}.{file_ext}" if file_ext else f"{timestamp}_{safe_name}"
        
        # Full path
        full_path = os.path.join(category_folder, new_filename)
        
        # Save file
        file.save(full_path)
        
        # Storage path is relative to FILE_STORAGE_ROOT for database storage
        job_folder_name = f"{job_number}{job_addendum}" if job_addendum else job_number
        from config import FILE_CATEGORY_FOLDERS
        folder_name = FILE_CATEGORY_FOLDERS.get(category, 'other')
        storage_path = f"jobs/{job_folder_name}/{folder_name}/{new_filename}"
        
        return storage_path, full_path
    
    @staticmethod
    def save_truck_file(file, truck_id, file_purpose, original_filename):
        """
        Save a file to the truck's folder structure.
        Returns (storage_path, full_path) tuple.
        """
        import os
        from werkzeug.utils import secure_filename
        
        # Map file_purpose to folder
        purpose_folders = {
            'bol': 'bols',
            'manifest': 'manifests',
            'mill_cert': 'mill_certs',
            'galv_cert': 'galv_certs',
            'paint_cert': 'paint_certs',
            'packing_slip': 'packing_slips',
            'other': 'other'
        }
        
        # Build folder path
        truck_folder = FileStorage.get_truck_folder(truck_id)
        purpose_folder = purpose_folders.get(file_purpose, 'other')
        full_folder = os.path.join(truck_folder, purpose_folder)
        FileStorage.ensure_folder_exists(full_folder)
        
        # Generate unique filename
        file_ext = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else ''
        safe_name = secure_filename(original_filename.rsplit('.', 1)[0] if '.' in original_filename else original_filename)
        timestamp = now_iso().replace(' ', '_').replace(':', '-')
        new_filename = f"{timestamp}_{safe_name}.{file_ext}" if file_ext else f"{timestamp}_{safe_name}"
        
        # Full path
        full_path = os.path.join(full_folder, new_filename)
        
        # Save file
        file.save(full_path)
        
        # Storage path relative to FILE_STORAGE_ROOT
        storage_path = f"trucks/truck_{truck_id:05d}/{purpose_folder}/{new_filename}"
        
        return storage_path, full_path
    
    @staticmethod
    def save_general_file(file, category, original_filename):
        """
        Save a file to the general folder (not tied to job or truck).
        Returns (storage_path, full_path) tuple.
        """
        import os
        from werkzeug.utils import secure_filename
        from config import FILE_CATEGORY_FOLDERS
        
        folder_name = FILE_CATEGORY_FOLDERS.get(category, 'other')
        full_folder = os.path.join(Config.GENERAL_FILES_FOLDER, folder_name)
        FileStorage.ensure_folder_exists(full_folder)
        
        # Generate unique filename
        file_ext = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else ''
        safe_name = secure_filename(original_filename.rsplit('.', 1)[0] if '.' in original_filename else original_filename)
        timestamp = now_iso().replace(' ', '_').replace(':', '-')
        new_filename = f"{timestamp}_{safe_name}.{file_ext}" if file_ext else f"{timestamp}_{safe_name}"
        
        full_path = os.path.join(full_folder, new_filename)
        file.save(full_path)
        
        storage_path = f"general/{folder_name}/{new_filename}"
        
        return storage_path, full_path
    
    @staticmethod
    def get_full_path(storage_path):
        """Convert storage_path to full filesystem path"""
        import os
        if storage_path:
            return os.path.join(Config.FILE_STORAGE_ROOT, storage_path)
        return None
    
    @staticmethod
    def delete_file(storage_path):
        """Delete a file from storage"""
        import os
        if storage_path:
            full_path = FileStorage.get_full_path(storage_path)
            if full_path and os.path.exists(full_path):
                os.remove(full_path)
                return True
        return False
    
    @staticmethod
    def link_file_to_job(file_id, job_id, reason='manual', auto=False, created_by=None):
        """Create a link between a file and a job"""
        conn = get_db()
        conn.execute('''
            INSERT INTO file_links (file_id, link_type, link_id, link_reason, auto_linked, created_at, created_by)
            VALUES (?, 'job', ?, ?, ?, ?, ?)
        ''', (file_id, job_id, reason, 1 if auto else 0, now_iso(), created_by))
        conn.commit()
        conn.close()
    
    @staticmethod
    def link_file_to_truck(file_id, truck_id, reason='manual', auto=False, created_by=None):
        """Create a link between a file and a truck"""
        conn = get_db()
        conn.execute('''
            INSERT INTO file_links (file_id, link_type, link_id, link_reason, auto_linked, created_at, created_by)
            VALUES (?, 'truck', ?, ?, ?, ?, ?)
        ''', (file_id, truck_id, reason, 1 if auto else 0, now_iso(), created_by))
        conn.commit()
        conn.close()
    
    @staticmethod
    def auto_link_truck_files_to_jobs(truck_id, file_id, created_by=None):
        """
        Automatically link a truck file to all jobs associated with that truck.
        Called when uploading a file to a truck.
        """
        conn = get_db()
        # Get all jobs on this truck
        jobs = conn.execute('SELECT job_id FROM truck_jobs WHERE truck_id = ?', (truck_id,)).fetchall()
        
        for job in jobs:
            # Check if link already exists
            existing = conn.execute('''
                SELECT id FROM file_links 
                WHERE file_id = ? AND link_type = 'job' AND link_id = ?
            ''', (file_id, job['job_id'])).fetchone()
            
            if not existing:
                conn.execute('''
                    INSERT INTO file_links (file_id, link_type, link_id, link_reason, auto_linked, created_at, created_by)
                    VALUES (?, 'job', ?, 'shipment', 1, ?, ?)
                ''', (file_id, job['job_id'], now_iso(), created_by))
        
        conn.commit()
        conn.close()
    
    @staticmethod
    def get_linked_files_for_job(job_id):
        """Get all files linked to a job (not directly uploaded to it)"""
        conn = get_db()
        files = conn.execute('''
            SELECT fa.*, fl.link_reason, fl.auto_linked,
                   CASE 
                       WHEN fa.truck_id IS NOT NULL THEN 'truck'
                       WHEN fa.bol_id IS NOT NULL THEN 'bol'
                       ELSE 'other'
                   END as source_type,
                   fa.truck_id as source_id
            FROM file_attachments fa
            JOIN file_links fl ON fa.id = fl.file_id
            WHERE fl.link_type = 'job' AND fl.link_id = ?
            ORDER BY fa.uploaded_at DESC
        ''', (job_id,)).fetchall()
        conn.close()
        return files
    
    @staticmethod
    def get_all_files_for_job(job_id):
        """
        Get all files for a job: both direct uploads AND linked files.
        Returns dict with 'direct' and 'linked' keys.
        """
        conn = get_db()
        
        # Direct files
        direct = conn.execute('''
            SELECT *, 'direct' as file_source FROM file_attachments 
            WHERE job_id = ? 
            ORDER BY uploaded_at DESC
        ''', (job_id,)).fetchall()
        
        # Linked files
        linked = conn.execute('''
            SELECT fa.*, fl.link_reason, fl.auto_linked, 'linked' as file_source,
                   CASE 
                       WHEN fa.truck_id IS NOT NULL THEN 'truck'
                       WHEN fa.bol_id IS NOT NULL THEN 'bol'
                       ELSE 'other'
                   END as source_type,
                   fa.truck_id as source_truck_id,
                   st.scheduled_date as truck_date
            FROM file_attachments fa
            JOIN file_links fl ON fa.id = fl.file_id
            LEFT JOIN scheduled_trucks st ON fa.truck_id = st.id
            WHERE fl.link_type = 'job' AND fl.link_id = ?
            ORDER BY fa.uploaded_at DESC
        ''', (job_id,)).fetchall()
        
        conn.close()
        return {'direct': direct, 'linked': linked}
    
    @staticmethod
    def remove_file_link(file_id, link_type, link_id):
        """Remove a specific file link"""
        conn = get_db()
        conn.execute('''
            DELETE FROM file_links 
            WHERE file_id = ? AND link_type = ? AND link_id = ?
        ''', (file_id, link_type, link_id))
        conn.commit()
        conn.close()
