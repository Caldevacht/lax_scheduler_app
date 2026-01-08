"""
Demo Shipping Data for LaX Scheduler
Creates truck/shipping records for the 5 demo jobs
Run after create_demo_data.py: python create_shipping_demo.py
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

def create_shipping_demo():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    print("Creating shipping demo data...")
    
    # Get job IDs
    jobs = {}
    for num in ['26001', '26002', '26003', '26004', '26005']:
        row = c.execute("SELECT id FROM jobs WHERE number = ?", (num,)).fetchone()
        if row:
            jobs[num] = row['id']
        else:
            print(f"  WARNING: Job {num} not found!")
    
    # =========================================================================
    # Ensure we have carriers
    # =========================================================================
    carriers = {
        'Decker Truck Line': None,
        'FedEx Freight': None,
        'Customer Pickup': None,
        'LaX Company Truck': None,
    }
    
    for name in carriers.keys():
        existing = c.execute("SELECT id FROM carriers WHERE name = ?", (name,)).fetchone()
        if existing:
            carriers[name] = existing['id']
        else:
            c.execute("""
                INSERT INTO carriers (name, carrier_type, entity_type, active, created_at)
                VALUES (?, 'freight', 'private_company', 1, ?)
            """, (name, now_iso()))
            carriers[name] = c.lastrowid
            print(f"  Created carrier: {name}")
    
    # =========================================================================
    # Ensure we have galvanizers
    # =========================================================================
    galvanizers = {}
    for name in ['AZZ Galvanizing', 'Valmont Galvanizing']:
        existing = c.execute("SELECT id FROM vendors WHERE name = ?", (name,)).fetchone()
        if existing:
            galvanizers[name] = existing['id']
        else:
            c.execute("""
                INSERT INTO vendors (name, vendor_type, active, created_at)
                VALUES (?, 'galvanizer', 1, ?)
            """, (name, now_iso()))
            galvanizers[name] = c.lastrowid
            print(f"  Created galvanizer: {name}")
    
    # =========================================================================
    # Clear existing demo trucks
    # =========================================================================
    c.execute("DELETE FROM scheduled_trucks WHERE notes LIKE 'DEMO:%'")
    
    # =========================================================================
    # Truck 1: Material delivery for Job 26003 (already arrived)
    # =========================================================================
    c.execute("""
        INSERT INTO scheduled_trucks 
        (truck_type, direction, carrier_type, carrier_id, carrier_name,
         scheduled_date, time_window, status, notes, created_by, created_at)
        VALUES ('material_delivery', 'inbound', 'private_company', ?, 'Decker Truck Line',
         ?, 'morning', 'complete', 'DEMO: Steel delivery for Rochester bridge project', 'System', ?)
    """, (carriers['Decker Truck Line'], past_date(2), now_iso()))
    truck1_id = c.lastrowid
    
    # Add stops
    c.execute("""
        INSERT INTO truck_stops (truck_id, stop_order, location_type, location_name, action,
            expected_date, status, notes)
        VALUES (?, 1, 'vendor', 'Nucor Steel - Norfolk, NE', 'pickup', ?, 'complete', 'Pickup 45,000 lbs structural steel')
    """, (truck1_id, past_date(3)))
    stop1_pickup = c.lastrowid
    
    c.execute("""
        INSERT INTO truck_stops (truck_id, stop_order, location_type, location_name, action,
            expected_date, status, notes)
        VALUES (?, 2, 'site_sg', 'Spring Grove, MN - Main Yard', 'dropoff', ?, 'complete', 'Delivered and unloaded')
    """, (truck1_id, past_date(2)))
    stop1_dropoff = c.lastrowid
    
    # Link job to truck
    if '26003' in jobs:
        c.execute("""
            INSERT INTO truck_jobs (truck_id, job_id, pickup_stop_id, dropoff_stop_id, notes)
            VALUES (?, ?, ?, ?, 'Bridge steel - 45,000 lbs W-shapes and plates')
        """, (truck1_id, jobs['26003'], stop1_pickup, stop1_dropoff))
    
    print(f"  Created Truck 1 (id={truck1_id}) - Material delivery COMPLETE")
    
    # =========================================================================
    # Truck 2: Outbound to galvanizer for Job 26004 (scheduled)
    # =========================================================================
    c.execute("""
        INSERT INTO scheduled_trucks 
        (truck_type, direction, carrier_type, carrier_id, carrier_name,
         galvanizer_vendor_id, scheduled_date, time_window, status, notes, created_by, created_at)
        VALUES ('galvanizing', 'outbound', 'private_company', ?, 'Decker Truck Line',
         ?, ?, 'morning', 'scheduled', 'DEMO: Galvanizing run - CarMax canopy parts', 'System', ?)
    """, (carriers['Decker Truck Line'], galvanizers['AZZ Galvanizing'], future_date(5), now_iso()))
    truck2_id = c.lastrowid
    
    # Add stops
    c.execute("""
        INSERT INTO truck_stops (truck_id, stop_order, location_type, location_name, action,
            expected_date, time_window, status, notes)
        VALUES (?, 1, 'site_sg', 'Spring Grove, MN - Loading Dock 2', 'pickup', ?, 'morning', 'pending', 'Load galv-ready pieces')
    """, (truck2_id, future_date(5)))
    stop2_pickup = c.lastrowid
    
    c.execute("""
        INSERT INTO truck_stops (truck_id, stop_order, location_type, location_name, action,
            expected_date, time_window, status, notes)
        VALUES (?, 2, 'galvanizer', 'AZZ Galvanizing - Blytheville, AR', 'dropoff', ?, 'afternoon', 'pending', 'Est. 12,000 lbs for galvanizing')
    """, (truck2_id, future_date(6)))
    stop2_dropoff = c.lastrowid
    
    if '26004' in jobs:
        c.execute("""
            INSERT INTO truck_jobs (truck_id, job_id, pickup_stop_id, dropoff_stop_id, notes)
            VALUES (?, ?, ?, ?, 'Canopy frame and supports - requires hot-dip galvanizing')
        """, (truck2_id, jobs['26004'], stop2_pickup, stop2_dropoff))
    
    print(f"  Created Truck 2 (id={truck2_id}) - To galvanizer SCHEDULED")
    
    # =========================================================================
    # Truck 3: Customer delivery for Job 26005 (scheduled - ships in 3 days)
    # =========================================================================
    c.execute("""
        INSERT INTO scheduled_trucks 
        (truck_type, direction, carrier_type, carrier_id, carrier_name,
         scheduled_date, time_window, estimated_time, status, notes, created_by, created_at)
        VALUES ('customer_delivery', 'outbound', 'private_company', ?, 'FedEx Freight',
         ?, 'morning', '08:00', 'scheduled', 'DEMO: Final delivery to Target - Loading dock steel', 'System', ?)
    """, (carriers['FedEx Freight'], future_date(3), now_iso()))
    truck3_id = c.lastrowid
    
    # Add stops
    c.execute("""
        INSERT INTO truck_stops (truck_id, stop_order, location_type, location_name, action,
            expected_date, time_window, status, notes)
        VALUES (?, 1, 'site_sg', 'Spring Grove, MN - Shipping Yard', 'pickup', ?, 'morning', 'pending', 'Load final shipment - painted and QC approved')
    """, (truck3_id, future_date(3)))
    stop3_pickup = c.lastrowid
    
    c.execute("""
        INSERT INTO truck_stops (truck_id, stop_order, location_type, location_name, action,
            expected_date, time_window, status, notes)
        VALUES (?, 2, 'customer', 'Target Distribution Center - Cedar Falls, IA', 'dropoff', ?, 'afternoon', 'pending', 'Delivery contact: Mike Johnson (319) 555-0142')
    """, (truck3_id, future_date(3)))
    stop3_dropoff = c.lastrowid
    
    if '26005' in jobs:
        c.execute("""
            INSERT INTO truck_jobs (truck_id, job_id, pickup_stop_id, dropoff_stop_id, notes)
            VALUES (?, ?, ?, ?, 'Complete loading dock package - 28,500 lbs')
        """, (truck3_id, jobs['26005'], stop3_pickup, stop3_dropoff))
    
    print(f"  Created Truck 3 (id={truck3_id}) - Customer delivery SCHEDULED")
    
    # =========================================================================
    # Truck 4: Inter-site transfer (SG to WW) - example multi-job truck
    # =========================================================================
    c.execute("""
        INSERT INTO scheduled_trucks 
        (truck_type, direction, carrier_type, carrier_id, carrier_name,
         scheduled_date, time_window, status, notes, created_by, created_at)
        VALUES ('inter_site', 'outbound', 'lax_internal', ?, 'LaX Company Truck',
         ?, 'morning', 'scheduled', 'DEMO: Weekly inter-site transfer run', 'System', ?)
    """, (carriers['LaX Company Truck'], future_date(2), now_iso()))
    truck4_id = c.lastrowid
    
    # Add stops - multi-stop route
    c.execute("""
        INSERT INTO truck_stops (truck_id, stop_order, location_type, location_name, action,
            expected_date, time_window, status, notes)
        VALUES (?, 1, 'site_sg', 'Spring Grove, MN - Main Yard', 'pickup', ?, 'morning', 'pending', 'Load cut parts for WW fabrication')
    """, (truck4_id, future_date(2)))
    
    c.execute("""
        INSERT INTO truck_stops (truck_id, stop_order, location_type, location_name, action,
            expected_date, time_window, status, notes)
        VALUES (?, 2, 'site_ww', 'Westby, WI - Fabrication Bay', 'both', ?, 'afternoon', 'pending', 'Dropoff SG parts, pickup finished assemblies')
    """, (truck4_id, future_date(2)))
    
    c.execute("""
        INSERT INTO truck_stops (truck_id, stop_order, location_type, location_name, action,
            expected_date, time_window, status, notes)
        VALUES (?, 3, 'site_sg', 'Spring Grove, MN - Paint Building', 'dropoff', ?, 'evening', 'pending', 'Return with WW assemblies for painting')
    """, (truck4_id, future_date(2)))
    
    print(f"  Created Truck 4 (id={truck4_id}) - Inter-site transfer SCHEDULED")
    
    # =========================================================================
    # Truck 5: Return from galvanizer (example inbound)
    # =========================================================================
    c.execute("""
        INSERT INTO scheduled_trucks 
        (truck_type, direction, carrier_type, carrier_id, carrier_name,
         galvanizer_vendor_id, scheduled_date, time_window, status, notes, created_by, created_at)
        VALUES ('galvanizing', 'inbound', 'private_company', ?, 'Decker Truck Line',
         ?, ?, 'afternoon', 'expected_arrival', 'DEMO: Galv return - previous job parts', 'System', ?)
    """, (carriers['Decker Truck Line'], galvanizers['Valmont Galvanizing'], future_date(1), now_iso()))
    truck5_id = c.lastrowid
    
    c.execute("""
        INSERT INTO truck_stops (truck_id, stop_order, location_type, location_name, action,
            expected_date, time_window, status, notes)
        VALUES (?, 1, 'galvanizer', 'Valmont Galvanizing - Valley, NE', 'pickup', ?, 'morning', 'pending', 'Pickup galvanized parts')
    """, (truck5_id, past_date(0)))
    
    c.execute("""
        INSERT INTO truck_stops (truck_id, stop_order, location_type, location_name, action,
            expected_date, time_window, status, notes)
        VALUES (?, 2, 'site_sg', 'Spring Grove, MN - Receiving', 'dropoff', ?, 'afternoon', 'pending', 'Inspect galv quality on arrival')
    """, (truck5_id, future_date(1)))
    
    print(f"  Created Truck 5 (id={truck5_id}) - Galv return EXPECTED")
    
    conn.commit()
    conn.close()
    
    print("\n" + "="*50)
    print("SHIPPING DEMO DATA CREATED")
    print("="*50)
    print("\nTrucks created:")
    print("  Truck 1 - Material delivery (COMPLETE) - Job 26003")
    print("  Truck 2 - To galvanizer (SCHEDULED) - Job 26004")
    print("  Truck 3 - Customer delivery (SCHEDULED) - Job 26005")
    print("  Truck 4 - Inter-site transfer (SCHEDULED)")
    print("  Truck 5 - Galv return (EXPECTED ARRIVAL)")
    print("\nView at: http://localhost:5000/shipping/trucks")
    print("Dashboard: http://localhost:5000/shipping")

if __name__ == '__main__':
    create_shipping_demo()
