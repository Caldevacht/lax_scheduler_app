"""
Demo Data Creation Script for LaX Scheduler
Creates 5 demo jobs at various stages for CEO presentation
Run once: python create_demo_data.py
"""
import sqlite3
import os
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'scheduler.db')

def now_iso():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')

def future_date(days):
    return (datetime.now() + timedelta(days=days)).strftime('%Y-%m-%d')

def past_date(days):
    return (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')

def create_demo_jobs():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    print("Creating demo jobs...")
    
    # =========================================================================
    # Job 26001 - Pre-Bid (Update existing or create)
    # =========================================================================
    existing = c.execute("SELECT id FROM jobs WHERE number = '26001'").fetchone()
    if existing:
        job1_id = existing['id']
        c.execute("""
            UPDATE jobs SET 
                description = 'Warehouse expansion steel package',
                customer_name = 'Acme Construction',
                bid_status = 'pre_bid',
                blueprint_status = 'none',
                material_received = 0,
                released_to_production = 0,
                hold_status = 0,
                priority = 5,
                current_ship_date = NULL,
                location = 'SG'
            WHERE id = ?
        """, (job1_id,))
        c.execute("DELETE FROM job_workcenters WHERE job_id = ?", (job1_id,))
        print(f"  Updated Job 26001 (id={job1_id}) - Pre-Bid stage")
    else:
        c.execute("""
            INSERT INTO jobs (number, addendum, description, customer_name, bid_status, 
                blueprint_status, material_received, released_to_production, hold_status,
                priority, location, created_at, created_by)
            VALUES ('26001', '', 'Warehouse expansion steel package', 'Acme Construction',
                'pre_bid', 'none', 0, 0, 0, 5, 'SG', ?, 'System')
        """, (now_iso(),))
        job1_id = c.lastrowid
        print(f"  Created Job 26001 (id={job1_id}) - Pre-Bid stage")
    
    # =========================================================================
    # Job 26002 - In Programming (Won, Preproduction)
    # =========================================================================
    existing = c.execute("SELECT id FROM jobs WHERE number = '26002'").fetchone()
    if existing:
        job2_id = existing['id']
        c.execute("DELETE FROM job_workcenters WHERE job_id = ?", (job2_id,))
    else:
        c.execute("""
            INSERT INTO jobs (number, addendum, description, customer_name, bid_status,
                blueprint_status, material_received, released_to_production, hold_status,
                priority, current_ship_date, location, created_at, created_by)
            VALUES ('26002', '', 'Equipment platform and stairs', 'Midwest Manufacturing',
                'won', 'approved', 0, 0, 0, 5, ?, 'SG', ?, 'System')
        """, (future_date(45), now_iso()))
        job2_id = c.lastrowid
    
    # Assign workcenters - Estimating/Detailing done, Programming in progress
    workcenters_26002 = [
        ('Estimating/Sales', 2, past_date(10), past_date(9)),  # Complete
        ('Detailing', 2, past_date(8), past_date(5)),          # Complete
        ('Programming', 1, past_date(2), None),                 # In Progress
        ('EPM', 0, None, None),
        ('Purchasing', 0, None, None),
        ('Python', 0, None, None),
        ('Fabrication', 0, None, None),
        ('Paint', 0, None, None),
    ]
    for wc, status, start, finish in workcenters_26002:
        c.execute("""
            INSERT INTO job_workcenters (job_id, workcenter_name, status, start_timestamp, 
                finish_timestamp, started_by, finished_by)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (job2_id, wc, status, start, finish, 
              'J. Smith' if start else None, 
              'J. Smith' if finish else None))
    
    print(f"  Created Job 26002 (id={job2_id}) - In Programming")
    
    # =========================================================================
    # Job 26003 - Material Arriving (Ready for shop release)
    # =========================================================================
    existing = c.execute("SELECT id FROM jobs WHERE number = '26003'").fetchone()
    if existing:
        job3_id = existing['id']
        c.execute("DELETE FROM job_workcenters WHERE job_id = ?", (job3_id,))
    else:
        c.execute("""
            INSERT INTO jobs (number, addendum, description, customer_name, bid_status,
                blueprint_status, material_received, material_received_by, material_received_at,
                released_to_production, hold_status, priority, current_ship_date, location, 
                created_at, created_by)
            VALUES ('26003', '', 'Pedestrian bridge components', 'City of Rochester',
                'won', 'approved', 1, 'Shipping Dept', ?, 1, 0, 7, ?, 'SG', ?, 'System')
        """, (now_iso(), future_date(21), now_iso()))
        job3_id = c.lastrowid
    
    # Update if exists to ensure correct state
    c.execute("""
        UPDATE jobs SET 
            description = 'Pedestrian bridge components',
            customer_name = 'City of Rochester',
            bid_status = 'won',
            blueprint_status = 'approved',
            material_received = 1,
            material_received_by = 'Shipping Dept',
            released_to_production = 1,
            released_by = 'Foreman',
            hold_status = 0,
            priority = 7,
            current_ship_date = ?
        WHERE id = ?
    """, (future_date(21), job3_id))
    
    # All preproduction done, shop ready to start
    workcenters_26003 = [
        ('Estimating/Sales', 2, past_date(20), past_date(19)),
        ('Detailing', 2, past_date(18), past_date(14)),
        ('Programming', 2, past_date(14), past_date(10)),
        ('EPM', 2, past_date(10), past_date(8)),
        ('Purchasing', 2, past_date(8), past_date(5)),
        ('Python', 0, None, None),          # Ready to start
        ('Saw', 0, None, None),             # Ready to start
        ('Dragon', 0, None, None),
        ('Fabrication', 0, None, None),
        ('Sandblasting', 0, None, None),
        ('Paint', 0, None, None),
        ('Quality Control', 0, None, None),
    ]
    for wc, status, start, finish in workcenters_26003:
        c.execute("""
            INSERT INTO job_workcenters (job_id, workcenter_name, status, start_timestamp,
                finish_timestamp, started_by, finished_by)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (job3_id, wc, status, start, finish,
              'M. Johnson' if start else None,
              'M. Johnson' if finish else None))
    
    print(f"  Created Job 26003 (id={job3_id}) - Material Arrived, Ready for Shop")
    
    # =========================================================================
    # Job 26004 - In Fabrication with PARTIAL HOLD
    # =========================================================================
    existing = c.execute("SELECT id FROM jobs WHERE number = '26004'").fetchone()
    if existing:
        job4_id = existing['id']
        c.execute("DELETE FROM job_workcenters WHERE job_id = ?", (job4_id,))
    else:
        c.execute("""
            INSERT INTO jobs (number, addendum, description, customer_name, bid_status,
                blueprint_status, material_received, released_to_production, hold_status,
                priority, current_ship_date, location, created_at, created_by)
            VALUES ('26004', '', 'EV charging station  canopy', 'CarMax',
                'won', 'approved', 1, 1, 0, 8, ?, 'SG', ?, 'System')
        """, (future_date(14), now_iso()))
        job4_id = c.lastrowid
    
    c.execute("""
        UPDATE jobs SET
            description = 'EV charging station canopy',
            customer_name = 'CarMax',
            bid_status = 'won',
            blueprint_status = 'approved',
            material_received = 1,
            released_to_production = 1,
            hold_status = 0,
            priority = 8,
            current_ship_date = ?
        WHERE id = ?
    """, (future_date(14), job4_id))
    
    # Cutting done, Fabrication in progress but ON HOLD
    workcenters_26004 = [
        ('Estimating/Sales', 2, past_date(30), past_date(29)),
        ('Detailing', 2, past_date(28), past_date(24)),
        ('Programming', 2, past_date(24), past_date(20)),
        ('EPM', 2, past_date(20), past_date(18)),
        ('Purchasing', 2, past_date(18), past_date(15)),
        ('Python', 2, past_date(10), past_date(7)),       # Complete
        ('Saw', 2, past_date(10), past_date(8)),          # Complete
        ('Dragon', 2, past_date(7), past_date(5)),        # Complete
        ('Fabrication', 1, past_date(4), None),           # In Progress - will be ON HOLD
        ('Sandblasting', 0, None, None),
        ('Paint', 0, None, None),
        ('Quality Control', 0, None, None),
    ]
    for wc, status, start, finish in workcenters_26004:
        c.execute("""
            INSERT INTO job_workcenters (job_id, workcenter_name, status, start_timestamp,
                finish_timestamp, started_by, finished_by)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (job4_id, wc, status, start, finish,
              'T. Williams' if start else None,
              'T. Williams' if finish else None))
    
    # Put Fabrication ON HOLD (workcenter-level hold)
    c.execute("""
        UPDATE job_workcenters SET 
            hold_status = 1, 
            hold_reason = 'Awaiting Customer Approval',
            hold_reason_custom = 'Waiting for custom mounting bracket specs from customer',
            hold_by = 'Foreman',
            hold_date = ?
        WHERE job_id = ? AND workcenter_name = 'Fabrication'
    """, (past_date(1), job4_id))
    
    print(f"  Created Job 26004 (id={job4_id}) - In Fabrication (PARTIAL HOLD)")
    
    # =========================================================================
    # Job 26005 - Ready to Ship (QC final approval)
    # =========================================================================
    existing = c.execute("SELECT id FROM jobs WHERE number = '26005'").fetchone()
    if existing:
        job5_id = existing['id']
        c.execute("DELETE FROM job_workcenters WHERE job_id = ?", (job5_id,))
    else:
        c.execute("""
            INSERT INTO jobs (number, addendum, description, customer_name, bid_status,
                blueprint_status, material_received, released_to_production, hold_status,
                priority, current_ship_date, location, created_at, created_by)
            VALUES ('26005', '', 'Loading dock steel package', 'Target Distribution',
                'won', 'approved', 1, 1, 0, 9, ?, 'SG', ?, 'System')
        """, (future_date(3), now_iso()))
        job5_id = c.lastrowid
    
    c.execute("""
        UPDATE jobs SET
            description = 'Loading dock steel package',
            customer_name = 'Target Distribution',
            bid_status = 'won',
            blueprint_status = 'approved',
            material_received = 1,
            released_to_production = 1,
            hold_status = 0,
            priority = 9,
            current_ship_date = ?
        WHERE id = ?
    """, (future_date(3), job5_id))
    
    # Everything done except QC (in progress)
    workcenters_26005 = [
        ('Estimating/Sales', 2, past_date(60), past_date(59)),
        ('Detailing', 2, past_date(58), past_date(50)),
        ('Programming', 2, past_date(50), past_date(45)),
        ('EPM', 2, past_date(45), past_date(42)),
        ('Purchasing', 2, past_date(42), past_date(38)),
        ('Python', 2, past_date(35), past_date(30)),
        ('Plasma Table', 2, past_date(35), past_date(31)),
        ('Dragon', 2, past_date(30), past_date(27)),
        ('Clipper', 2, past_date(30), past_date(28)),
        ('Fabrication', 2, past_date(25), past_date(15)),
        ('Sandblasting', 2, past_date(14), past_date(12)),
        ('Paint', 2, past_date(12), past_date(8)),
        ('Hardware', 2, past_date(8), past_date(6)),
        ('Quality Control', 1, past_date(2), None),      # In Progress - final step
    ]
    for wc, status, start, finish in workcenters_26005:
        c.execute("""
            INSERT INTO job_workcenters (job_id, workcenter_name, status, start_timestamp,
                finish_timestamp, started_by, finished_by)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (job5_id, wc, status, start, finish,
              'R. Davis' if start else None,
              'R. Davis' if finish else None))
    
    print(f"  Created Job 26005 (id={job5_id}) - Ready to Ship (QC in progress)")
    
    # =========================================================================
    # Add some demo notes
    # =========================================================================
    c.execute("DELETE FROM notes WHERE text LIKE 'DEMO:%'")
    
    notes = [
        (job2_id, 'Programming', 'DEMO: NC files 80% complete, finishing complex cuts tomorrow', 'J. Smith'),
        (job3_id, '', 'DEMO: All material received and verified. Ready for cutting.', 'Shipping Dept'),
        (job4_id, 'Fabrication', 'DEMO: Assembly complete, welding paused waiting for customer bracket specs', 'T. Williams'),
        (job4_id, '', 'DEMO: Customer contacted - expecting specs by Friday', 'Project Manager'),
        (job5_id, 'Quality Control', 'DEMO: Final inspection in progress. Paint quality excellent.', 'QC Inspector'),
    ]
    
    for job_id, wc, text, user in notes:
        c.execute("""
            INSERT INTO notes (job_id, workcenter_name, text, timestamp, user_name)
            VALUES (?, ?, ?, ?, ?)
        """, (job_id, wc, text, now_iso(), user))
    
    print("  Added demo notes")
    
    conn.commit()
    conn.close()
    
    print("\n" + "="*50)
    print("DEMO DATA CREATED SUCCESSFULLY")
    print("="*50)
    print("\nJobs created:")
    print("  26001 - Acme Construction      - Pre-Bid")
    print("  26002 - Midwest Manufacturing  - In Programming")
    print("  26003 - City of Rochester      - Material Arrived, Ready for Shop")
    print("  26004 - CarMax                 - In Fabrication (PARTIAL HOLD)")
    print("  26005 - Target Distribution    - Ready to Ship (QC in progress)")
    print("\nView at: http://localhost:5000/jobs")
    print("TV Display: http://localhost:5000/tv")

if __name__ == '__main__':
    create_demo_jobs()
