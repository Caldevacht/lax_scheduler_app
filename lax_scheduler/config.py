"""
LaX Fabricating Scheduler - Configuration
Aligned with PLAN.md v2.0
"""
import os

class Config:
    # Flask settings
    SECRET_KEY = os.environ.get('FLASK_SECRET_KEY') or 'lax-fabricating-secret-key-change-in-production'
    
    # Database
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DATABASE = os.path.join(BASE_DIR, 'data', 'scheduler.db')
    
    # File uploads - Structured storage system
    # Legacy upload folder (for backward compatibility during migration)
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
    
    # New structured file storage paths
    FILE_STORAGE_ROOT = os.path.join(BASE_DIR, 'file_storage')
    JOB_FILES_FOLDER = os.path.join(FILE_STORAGE_ROOT, 'jobs')
    TRUCK_FILES_FOLDER = os.path.join(FILE_STORAGE_ROOT, 'trucks')
    GENERAL_FILES_FOLDER = os.path.join(FILE_STORAGE_ROOT, 'general')
    
    ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx', 'xls', 'xlsx', 'nc', 'nc1', 'step', 'stp', 'mp4', 'mov', 'avi'}
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB max upload (for videos)
    
    # Email settings (configure later)
    SMTP_SERVER = os.environ.get('SMTP_SERVER', 'smtp.gmail.com')
    SMTP_PORT = int(os.environ.get('SMTP_PORT', 587))
    SMTP_USER = os.environ.get('SMTP_USER', '')
    SMTP_PASS = os.environ.get('SMTP_PASS', '')
    
    # Session settings
    SESSION_TIMEOUT_MINUTES = 480  # 8 hours
    
    # Auto-refresh interval for TV displays (milliseconds)
    TV_REFRESH_INTERVAL = 30000  # 30 seconds


# =============================================================================
# WORKCENTERS - Matching PLAN.md Section 4 exactly
# =============================================================================

# Complete workcenter list with location availability
WORKCENTERS_BY_LOCATION = {
    "Estimating/Sales": {"MN": True, "WI": False, "category": "Office"},
    "Detailing": {"MN": True, "WI": False, "category": "Office"},
    "Programming": {"MN": True, "WI": False, "category": "Office"},
    "EPM": {"MN": True, "WI": False, "category": "Office"},
    "Purchasing": {"MN": True, "WI": False, "category": "Office"},
    "Hardware": {"MN": True, "WI": False, "category": "Office/Shop"},
    "Quality Control": {"MN": True, "WI": False, "category": "Office/Shop"},
    "Shipping": {"MN": True, "WI": True, "category": "Both"},
    "Python": {"MN": True, "WI": True, "category": "Shop"},
    "Plasma Table": {"MN": True, "WI": True, "category": "Shop"},
    "Saw": {"MN": True, "WI": True, "category": "Shop"},
    "Fabrication": {"MN": True, "WI": True, "category": "Shop"},
    "Dragon": {"MN": True, "WI": False, "category": "Shop"},
    "Clipper": {"MN": True, "WI": False, "category": "Shop"},
    "Brake": {"MN": True, "WI": False, "category": "Shop"},
    "Shear": {"MN": True, "WI": False, "category": "Shop"},
    "Vernon": {"MN": False, "WI": True, "category": "Shop"},
    "Sandblasting": {"MN": True, "WI": False, "category": "Shop"},
    "Paint": {"MN": True, "WI": False, "category": "Shop"},
}

# Simple list for backwards compatibility
WORKCENTERS = list(WORKCENTERS_BY_LOCATION.keys())

# Workcenters available at each location
MINNESOTA_WORKCENTERS = [wc for wc, info in WORKCENTERS_BY_LOCATION.items() if info["MN"]]
WISCONSIN_WORKCENTERS = [wc for wc, info in WORKCENTERS_BY_LOCATION.items() if info["WI"]]

# Cutting workcenters (can run in parallel)
CUTTING_WORKCENTERS = ["Python", "Plasma Table", "Saw", "Vernon"]

# Drilling/punching workcenters (can run in parallel after cutting)
DRILLING_WORKCENTERS = ["Dragon", "Clipper", "Brake", "Shear"]

# Shop floor workcenters requiring: Programming complete + Material received + Foreman release
SHOP_FLOOR_WORKCENTERS = [
    "Python", "Plasma Table", "Saw", "Vernon",
    "Dragon", "Clipper", "Brake", "Shear",
    "Fabrication", "Sandblasting", "Paint"
]

# Office/preproduction workcenters (no foreman release needed)
OFFICE_WORKCENTERS = ["Estimating/Sales", "Detailing", "Programming", "EPM", "Purchasing"]

# Workcenters that can place holds blocking downstream work
HOLD_CAPABLE_WORKCENTERS = [
    "Estimating/Sales",
    "Detailing", 
    "Programming",
    "Purchasing",
    "Quality Control"
]

# Alias for backward compatibility
PROGRAMMING_DEPENDENT_WORKCENTERS = SHOP_FLOOR_WORKCENTERS


# =============================================================================
# BID STATUSES - PLAN.md Section 7
# =============================================================================

BID_STATUSES = [
    ("pre_bid", "Pre-Bid"),
    ("bid_pending", "Bid Pending"),
    ("won", "Won"),
    ("lost", "Lost")
]


# =============================================================================
# LOCATIONS - PLAN.md Section 5
# =============================================================================

LOCATIONS = [
    ("SG", "Spring Grove, MN"),
    ("WW", "Westby, WI"),
    ("SG+WW", "Both Locations")
]


# =============================================================================
# USER ROLES - PLAN.md Section 6 (7-tier hierarchy)
# =============================================================================

ROLES = {
    'admin': 7,              # Full access, system configuration
    'foreman': 6,            # Edit jobs, set priority, release to production, assign workcenters
    'estimator': 5,          # Create jobs, change bid status, suggest priority
    'project_manager': 4,    # Create/edit jobs, suggest priority, put on hold
    'office': 3,             # Mark workcenter complete, upload files, send notes
    'shop_supervisor': 3,    # Same as office (different title for morale)
    'worker': 1,             # View workcenter queue only, send notes to foreman
}

# Legacy role mappings for backward compatibility
ROLE_ALIASES = {
    'management': 'project_manager',
    'manager': 'project_manager',
}


# =============================================================================
# PRIORITY SYSTEM - PLAN.md Section 4 (1-10 scale)
# =============================================================================

# Global job priority levels (1-10)
PRIORITY_LEVELS = [
    (10, "Emergency", "🔥 Stop everything else"),
    (9, "Critical", "🔥 Top priority"),
    (8, "Urgent", "⚡ Very high priority"),
    (7, "High", "⚡ High priority"),
    (6, "Above Normal", "Above standard flow"),
    (5, "Normal", "Standard flow"),
    (4, "Below Normal", "Below standard flow"),
    (3, "Low", "📦 Low priority"),
    (2, "Very Low", "📦 Fill-in work"),
    (1, "Backlog", "📦 No rush at all"),
]

# Default priority for new jobs
DEFAULT_PRIORITY = 5


# =============================================================================
# BLUEPRINT STATUSES - PLAN.md Section 3 (Gate 1)
# =============================================================================

BLUEPRINT_STATUSES = [
    ("none", "No Blueprints Yet"),
    ("preliminary", "Preliminary (Bid) Prints"),
    ("submitted", "Submitted for Customer Approval"),
    ("approved", "Customer Approved - Ready to Proceed"),
    ("revision", "Revision Requested")
]


# =============================================================================
# HOLD REASONS - PLAN.md Appendix B
# =============================================================================

HOLD_REASONS = [
    ("customer_delay", "Customer Delay"),
    ("waiting_blueprints", "Waiting for Approved Blueprints"),
    ("machine_down", "Machine Down"),
    ("material_not_received", "Material Not Received"),
    ("awaiting_approval", "Awaiting Customer Approval"),
    ("site_issues", "Site Issues / Shipment Delayed"),
    ("prioritizing_other", "Prioritizing Another Job"),
    ("other", "Other (see notes)")
]


# =============================================================================
# FILE CATEGORIES - PLAN.md Appendix C (18 categories)
# =============================================================================

FILE_CATEGORIES = [
    ("bid_letter", "Bid Letters"),
    ("preliminary_blueprint", "Preliminary Blueprints"),
    ("approved_blueprint", "Approved Blueprints"),
    ("shop_drawing", "Shop Drawings"),
    ("nc_file", "NC Files / Program Files"),
    ("cut_list", "Cut Lists"),
    ("buy_list", "Buy Lists"),
    ("purchase_order", "Purchase Orders"),
    ("mill_cert", "Mill Certs"),
    ("paint_cert", "Paint Certs"),
    ("galv_cert", "Galvanizing Certs"),
    ("bol", "Bills of Lading"),
    ("photo", "Photos"),
    ("video", "Videos"),
    ("order_entry", "Order Entry Cards"),
    ("pdf", "Generic PDFs"),
    ("excel", "Excel Files"),
    ("other", "Other")
]

# Map file categories to folder names (for structured storage)
FILE_CATEGORY_FOLDERS = {
    "bid_letter": "bid_letters",
    "preliminary_blueprint": "blueprints",
    "approved_blueprint": "blueprints",
    "shop_drawing": "shop_drawings",
    "nc_file": "nc_files",
    "cut_list": "cut_lists",
    "buy_list": "buy_lists",
    "purchase_order": "purchase_orders",
    "mill_cert": "mill_certs",
    "paint_cert": "paint_certs",
    "galv_cert": "galv_certs",
    "bol": "shipping",
    "photo": "photos",
    "video": "videos",
    "order_entry": "order_entry",
    "pdf": "documents",
    "excel": "spreadsheets",
    "other": "other"
}


# =============================================================================
# FABRICATION SUB-STATUSES - PLAN.md Section 4
# =============================================================================

FABRICATION_SUB_STATUSES = [
    ("not_started", "Not Started"),
    ("assembly_in_progress", "Assembly In Progress"),
    ("assembly_complete", "Assembly Complete"),
    ("welding_in_progress", "Welding In Progress"),
    ("welding_complete", "Welding Complete"),
    ("complete", "Fabrication Complete")
]


# =============================================================================
# PHOTO STAGES - PLAN.md Section 14 (QC)
# =============================================================================

PHOTO_STAGES = [
    ("receiving", "Material Receiving"),
    ("in_process", "In Process"),
    ("post_fab", "Post-Fabrication"),
    ("post_paint", "Post-Paint"),
    ("before_departure", "Before Departure"),
    ("loaded", "Loaded on Truck"),
    ("delivered", "Delivered to Site")
]


# =============================================================================
# PURCHASING - PLAN.md Section 13
# =============================================================================

PO_ITEM_CATEGORIES = [
    ("steel", "Steel / Raw Material"),
    ("hardware", "Hardware / Fasteners"),
    ("grating", "Bar Grating"),
    ("anchor_bolts", "Anchor Bolts"),
    ("consumables", "Consumables"),
    ("services", "Outside Services"),
    ("misc", "Miscellaneous")
]

PO_UNITS = [
    ("ea", "Each"),
    ("lbs", "Pounds"),
    ("ft", "Feet"),
    ("lf", "Linear Feet"),
    ("pcs", "Pieces"),
    ("box", "Box"),
    ("lot", "Lot")
]

PO_STATUSES = [
    ("draft", "Draft"),
    ("submitted", "Submitted to Vendor"),
    ("confirmed", "Vendor Confirmed"),
    ("partial", "Partially Received"),
    ("received", "Fully Received"),
    ("cancelled", "Cancelled")
]

PO_LINE_STATUSES = [
    ("pending", "Pending"),
    ("ordered", "Ordered"),
    ("partial", "Partial Delivery"),
    ("received", "Received"),
    ("backordered", "Backordered"),
    ("cancelled", "Cancelled")
]


# =============================================================================
# NOTIFICATION TYPES - PLAN.md implied
# =============================================================================

NOTIFICATION_TYPES = [
    ("job_created", "Job Created", "📋"),
    ("job_assigned", "Job Assigned", "🔔"),
    ("job_released", "Job Released to Production", "🚀"),
    ("job_completed", "Job Completed", "✅"),
    ("bid_won", "Bid Won", "🎉"),
    ("bid_lost", "Bid Lost", "📉"),
    ("hold_placed", "Hold Placed", "🛑"),
    ("hold_released", "Hold Released", "✅"),
    ("material_received", "Material Received", "📦"),
    ("note_added", "Note Added", "📝"),
    ("note_mention", "Mentioned in Note", "👋"),
    ("po_created", "PO Created", "🛒"),
    ("po_received", "PO Items Received", "📦"),
    ("blueprint_approved", "Blueprints Approved", "📋"),
    ("deadline_warning", "Deadline Approaching", "⚠️"),
    ("qc_approved", "QC Approved", "✅"),
    ("system", "System Message", "ℹ️")
]


# =============================================================================
# TRUCK SCHEDULING - New feature for shipping management
# =============================================================================

# Truck types
TRUCK_TYPES = [
    ("material_delivery", "Material Delivery"),
    ("inter_site", "Inter-site Transfer"),
    ("galvanizing", "Galvanizing"),
    ("customer_delivery", "Customer Delivery")
]

# Carrier/entity types (who is providing the truck)
CARRIER_ENTITY_TYPES = [
    ("customer", "Customer"),
    ("private_company", "Private Shipping Company"),
    ("private_trucker", "Private Trucker"),
    ("vendor", "Vendor"),
    ("galvanizer", "Galvanizer"),
    ("lax_internal", "LaX Internal (Company Vehicle)")
]

# Time windows for scheduling
TIME_WINDOWS = [
    ("morning", "Morning (6am - 12pm)"),
    ("afternoon", "Afternoon (12pm - 5pm)"),
    ("evening", "Evening (5pm - 9pm)"),
    ("overnight", "Overnight/Early (9pm - 6am)")
]

# Truck statuses
TRUCK_STATUSES = [
    ("scheduled", "Scheduled"),
    ("expected_arrival", "Expected Arrival"),
    ("loading_unloading", "Loading/Unloading"),
    ("complete", "Complete"),
    ("cancelled", "Cancelled")
]

# Stop location types
STOP_LOCATION_TYPES = [
    ("site_sg", "Site - Spring Grove, MN"),
    ("site_ww", "Site - Westby, WI"),
    ("galvanizer", "Galvanizer"),
    ("customer", "Customer"),
    ("vendor", "Vendor")
]

# Stop actions
STOP_ACTIONS = [
    ("pickup", "Pickup"),
    ("dropoff", "Dropoff"),
    ("both", "Pickup & Dropoff")
]

# Stop statuses
STOP_STATUSES = [
    ("pending", "Pending"),
    ("arrived", "Arrived"),
    ("loading_unloading", "Loading/Unloading"),
    ("complete", "Complete")
]

# File purposes for truck-related documents
TRUCK_FILE_PURPOSES = [
    ("bol", "Bill of Lading"),
    ("manifest", "Shipping Manifest"),
    ("mill_cert", "Mill Certificate"),
    ("galv_cert", "Galvanizing Certificate"),
    ("paint_cert", "Paint Certificate"),
    ("packing_slip", "Packing Slip"),
    ("other", "Other")
]

# File purpose to workcenter routing (which workcenters see which file types)
FILE_PURPOSE_ROUTING = {
    "bol": ["Shipping"],
    "manifest": ["Shipping"],
    "mill_cert": ["Quality Control", "Purchasing", "Shipping"],
    "galv_cert": ["Quality Control", "Shipping"],
    "paint_cert": ["Quality Control", "Paint"],
    "packing_slip": ["Shipping", "Purchasing"],
    "other": ["Shipping"]
}


# =============================================================================
# EMAIL SETTINGS
# =============================================================================

EMAIL_CONFIG = {
    'SMTP_SERVER': 'smtp.gmail.com',
    'SMTP_PORT': 587,
    'SMTP_USER': '',  # Set via environment
    'SMTP_PASS': '',  # Set via environment
    'FROM_NAME': 'LaX Scheduler',
    'ENABLED': False  # Set to True when configured
}
