"""
Database Migration Script for LaX Scheduler
Aligns database with PLAN.md v2.0

Run this ONCE before starting the app after updating config.py and models.py
"""
import sqlite3
import os

# Path to database
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'scheduler.db')

def get_columns(cursor, table_name):
    """Get list of column names for a table"""
    cursor.execute(f"PRAGMA table_info({table_name})")
    return [row[1] for row in cursor.fetchall()]

def migrate():
    if not os.path.exists(DB_PATH):
        print("Database doesn't exist yet. Run app.py to create it.")
        return
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    print("Starting migration...")
    
    # =========================================================================
    # JOBS TABLE MIGRATIONS
    # =========================================================================
    job_cols = get_columns(c, 'jobs')
    
    # Add bid_status if missing
    if 'bid_status' not in job_cols:
        print("  Adding jobs.bid_status...")
        c.execute("ALTER TABLE jobs ADD COLUMN bid_status TEXT DEFAULT 'pre_bid'")
        # Set existing jobs to 'won' so they continue working
        c.execute("UPDATE jobs SET bid_status = 'won' WHERE bid_status IS NULL OR bid_status = 'pre_bid'")
    
    # Add released_to_production if missing
    if 'released_to_production' not in job_cols:
        print("  Adding jobs.released_to_production...")
        c.execute("ALTER TABLE jobs ADD COLUMN released_to_production INTEGER DEFAULT 0")
        # Release all existing jobs so they continue working
        c.execute("UPDATE jobs SET released_to_production = 1")
    
    if 'released_by' not in job_cols:
        print("  Adding jobs.released_by...")
        c.execute("ALTER TABLE jobs ADD COLUMN released_by TEXT")
    
    if 'released_at' not in job_cols:
        print("  Adding jobs.released_at...")
        c.execute("ALTER TABLE jobs ADD COLUMN released_at TEXT")
    
    # Add material_received if missing
    if 'material_received' not in job_cols:
        print("  Adding jobs.material_received...")
        c.execute("ALTER TABLE jobs ADD COLUMN material_received INTEGER DEFAULT 0")
        # Mark existing production jobs as material received
        c.execute("UPDATE jobs SET material_received = 1 WHERE released_to_production = 1")
    
    if 'material_received_by' not in job_cols:
        print("  Adding jobs.material_received_by...")
        c.execute("ALTER TABLE jobs ADD COLUMN material_received_by TEXT")
    
    if 'material_received_at' not in job_cols:
        print("  Adding jobs.material_received_at...")
        c.execute("ALTER TABLE jobs ADD COLUMN material_received_at TEXT")
    
    # =========================================================================
    # JOB_WORKCENTERS TABLE MIGRATIONS
    # =========================================================================
    jw_cols = get_columns(c, 'job_workcenters')
    
    # Add priority_override if missing
    if 'priority_override' not in jw_cols:
        print("  Adding job_workcenters.priority_override...")
        c.execute("ALTER TABLE job_workcenters ADD COLUMN priority_override INTEGER")
    
    # Add fab_sub_status if missing
    if 'fab_sub_status' not in jw_cols:
        print("  Adding job_workcenters.fab_sub_status...")
        c.execute("ALTER TABLE job_workcenters ADD COLUMN fab_sub_status TEXT")
    
    # =========================================================================
    # FIX PRIORITY VALUES (convert old 1-4 scale to new 1-10 scale)
    # =========================================================================
    print("  Updating priority values to 1-10 scale...")
    # Old: 1=Backlog, 2=Standard, 3=Rush, 4=Hot
    # New: 1=Backlog, 5=Normal, 7=High, 10=Emergency
    c.execute("UPDATE jobs SET priority = 1 WHERE priority = 1")  # Backlog stays 1
    c.execute("UPDATE jobs SET priority = 5 WHERE priority = 2")  # Standard -> Normal (5)
    c.execute("UPDATE jobs SET priority = 7 WHERE priority = 3")  # Rush -> High (7)
    c.execute("UPDATE jobs SET priority = 10 WHERE priority = 4") # Hot -> Emergency (10)
    
    # =========================================================================
    # FIX BLUEPRINT STATUS VALUES
    # =========================================================================
    print("  Updating blueprint status values...")
    c.execute("UPDATE jobs SET blueprint_status = 'none' WHERE blueprint_status IS NULL")
    c.execute("UPDATE jobs SET blueprint_status = 'preliminary' WHERE blueprint_status = 'bid'")
    
    # =========================================================================
    # UPDATE WORKCENTER NAMES (if old names exist)
    # =========================================================================
    print("  Updating workcenter names...")
    
    # Rename workcenters in job_workcenters
    c.execute("UPDATE job_workcenters SET workcenter_name = 'EPM' WHERE workcenter_name = 'Electronic Parts Management'")
    c.execute("UPDATE job_workcenters SET workcenter_name = 'Sandblasting' WHERE workcenter_name = 'Sand Blasting'")
    
    # Rename workcenters in user_workcenters
    c.execute("UPDATE user_workcenters SET workcenter_name = 'EPM' WHERE workcenter_name = 'Electronic Parts Management'")
    c.execute("UPDATE user_workcenters SET workcenter_name = 'Sandblasting' WHERE workcenter_name = 'Sand Blasting'")
    
    # Remove deprecated workcenters
    c.execute("DELETE FROM job_workcenters WHERE workcenter_name IN ('Preproduction', 'Revisions / Fixups')")
    c.execute("DELETE FROM user_workcenters WHERE workcenter_name IN ('Preproduction', 'Revisions / Fixups')")
    
    # =========================================================================
    # COMMIT
    # =========================================================================
    conn.commit()
    conn.close()
    
    print("\nMigration complete!")
    print("You can now run: python app.py")

if __name__ == '__main__':
    migrate()
