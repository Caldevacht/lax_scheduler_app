# CLAUDE.md - AI Assistant Context for LaX Scheduler

> **CURRENT STATUS:** Demo-ready as of January 8, 2026
> **APP URL:** http://localhost:5000
> **LOGIN:** admin / admin123

---

## Project Summary

**LaX Scheduler** is a job tracking system for LaX Fabricating (steel fabrication). Replaces paper travelers with digital tracking from bid through shipment.

| Item | Value |
|------|-------|
| Stack | Python/Flask, SQLite, Jinja2 templates |
| Working Directory | `C:\Users\jonathanwood\Documents\lax_scheduler` |
| Database | `data/scheduler.db` |
| Demo Date | January 8, 2026 @ 11:00 AM CST |
| Full Launch | January 31, 2026 |

---

## Quick Start

```bash
cd C:\Users\jonathanwood\Documents\lax_scheduler
python app.py
```

Then open: http://localhost:5000

---

## Key Files

| File | Purpose | Lines |
|------|---------|-------|
| `app.py` | All Flask routes, main application | ~4,900 |
| `config.py` | Constants, workcenter lists, settings | ~300 |
| `models.py` | Database schema, User/Job/Note/Truck classes | ~800 |
| `templates/*.html` | Jinja2 templates (40+ files) | - |
| `PLAN.md` | Full specification document | - |

---

## Locations

| Code | Location | Notes |
|------|----------|-------|
| SG | Spring Grove, Minnesota | Primary - all office functions |
| WW | Westby, Wisconsin | Growth location |
| SG+WW | Both | Jobs worked at both locations |

---

## Workcenters (from config.py)

### Office Workcenters
- Estimating/Sales, Detailing, Programming, EPM, Purchasing

### Shop Workcenters  
- Python, Plasma Table, Saw, Vernon (WI only)
- Dragon, Clipper, Brake, Shear
- Fabrication, Sandblasting, Paint

### Support Workcenters
- Hardware, Quality Control, Shipping

### Location-Specific
- **Minnesota Only:** Detailing, Programming, EPM, Dragon, Clipper, Brake, Shear, Sandblasting, Paint
- **Wisconsin Only:** Vernon
- **Both:** Python, Plasma Table, Saw, Fabrication, Shipping

---

## Permission System (Actual Implementation)

| Level | Role | Key Permissions |
|-------|------|-----------------|
| 7 | admin | Full access |
| 6 | foreman | Edit jobs, assign workcenters, hold/release, delete |
| 5 | estimator | Create jobs, change bid status |
| 4 | project_manager | Create/edit jobs, hold capability |
| 3 | office / shop_supervisor | Mark WC complete, upload files |
| 1 | worker | View queue, add notes |

**Legacy aliases:** `management` → estimator level, `manager` → project_manager level

---

## Priority System

| Value | Name | Display |
|-------|------|---------|
| 10 | Emergency | 🔥 Stop everything |
| 7 | High | ⚡ High priority |
| 5 | Normal | Standard (default) |
| 3 | Low | 📦 Low priority |
| 1 | Backlog | Fill-in work |

---

## Key Routes Reference

### Main Pages
| Route | URL | Description |
|-------|-----|-------------|
| Home | `/` | Dashboard with stats |
| Jobs List | `/jobs` | All active jobs |
| Job Detail | `/job/<id>` | Single job view |
| New Job | `/job/new` | Create job |
| Search | `/search?q=` | Search jobs |

### Workcenters
| Route | URL | Description |
|-------|-----|-------------|
| Station | `/station/<workcenter>` | Workcenter queue |
| Station Files | `/workcenter/<wc>/files` | Files for workcenter |

### TV Displays
| Route | URL | Description |
|-------|-----|-------------|
| TV Overview | `/tv` | All jobs overview |
| TV Workcenter | `/tv/workcenter/<wc>` | Single workcenter |
| TV Board | `/tv/board/<id>` | Custom multi-WC board |

### Shipping & Logistics
| Route | URL | Description |
|-------|-----|-------------|
| Shipping Dashboard | `/shipping` | Main shipping hub |
| Shipping Calendar | `/shipping/calendar` | Calendar view |
| Truck List | `/shipping/trucks` | All scheduled trucks |
| Schedule Truck | `/shipping/truck/schedule` | New truck |
| Truck Detail | `/shipping/truck/<id>` | Single truck |
| BoL List | `/shipping/bol` | Bills of lading |
| Carriers | `/shipping/carriers` | Carrier management |

### Purchasing
| Route | URL | Description |
|-------|-----|-------------|
| PO Dashboard | `/purchasing` | Purchase orders |
| New PO | `/purchasing/po/new` | Create PO |
| PO Detail | `/purchasing/po/<id>` | Single PO |

### Admin
| Route | URL | Description |
|-------|-----|-------------|
| Users | `/admin/users` | User management |
| TV Boards | `/admin/tv-boards` | Configure TV displays |

### Other
| Route | URL | Description |
|-------|-----|-------------|
| Reports | `/reports` | Analytics dashboard |
| Calendar | `/calendar` | Ship dates calendar |
| Notifications | `/notifications` | User notifications |
| QC Photos | `/qc/photos` | Photo documentation |

---

## Implementation Status

### ✅ Fully Working
- User authentication with role-based permissions
- Job CRUD with full workflow (create → assign → production → complete)
- Bid status workflow (Pre-Bid → Pending → Won/Lost)
- Workcenter assignment and status tracking
- Job-level and workcenter-level holds
- Material received tracking
- Release to production workflow
- TV displays (overview, workcenter, custom boards)
- Notes system
- File uploads with categorization
- Shipping dashboard with truck scheduling
- Shipping calendar with date navigation
- Job ↔ Truck cross-linking
- Galvanizing tracking with truck integration
- Purchase order system
- QC photo documentation
- Reports and analytics
- In-app notifications

### ⚠️ Partial / Needs Testing
- Email notifications (SMTP not configured)
- Heat number mill cert tracking
- File auto-linking between trucks and jobs

### ❌ Not Implemented
- Per-workcenter priority override
- Note acknowledgment tracking
- Fabrication sub-statuses (Assembly/Welding)
- Lost bid dedicated archive search

---

## Database Tables

### Core
- `users`, `user_workcenters`
- `jobs`, `job_workcenters`
- `notes`, `audit_log`

### Shipping
- `scheduled_trucks`, `truck_stops`, `truck_jobs`
- `bills_of_lading`, `bol_jobs`
- `galvanizing`
- `carriers`, `vendors`, `vendor_addresses`, `contacts`
- `heat_numbers`, `heat_number_history`

### Purchasing
- `purchase_orders`, `po_line_items`, `po_receipts`

### Files & Display
- `file_attachments`, `file_links`
- `tv_displays`
- `notifications`, `notification_preferences`

---

## Workflow Gates

1. **Customer Approved Blueprints** → Required before production
2. **Programming Complete** → Required before cutting workcenters
3. **Material Received** → Required before shop floor work
4. **Foreman Release** → Explicit release to production
5. **QC Approval** → Required before shipping

---

## AI Development Instructions

When working on this codebase:

### DO
- Read relevant templates before modifying routes
- Check `config.py` for constants before hardcoding values
- Use existing patterns from similar features
- Test changes at http://localhost:5000
- Keep routes in logical groups in app.py
- Use `flash()` for user feedback
- Use `log_audit()` for important actions

### DON'T
- Restructure the database without explicit approval
- Change authentication/permission logic without testing
- Remove existing functionality to add new features
- Hardcode values that exist in config.py

### Code Patterns

**Adding a new route:**
```python
@app.route('/path')
@role_required('manager')  # or @login_required
def route_name():
    conn = get_db()
    # ... queries ...
    conn.close()
    return render_template('template.html', data=data)
```

**Logging an audit:**
```python
log_audit(job_id, 'Action Name', 'Description', session['user_id'], session['user_name'])
```

**Flash messages:**
```python
flash('Success message', 'success')
flash('Warning message', 'warning')
flash('Error message', 'danger')
```

### Template Patterns

**Extending base:**
```html
{% extends "base.html" %}
{% block title %}Page Title{% endblock %}
{% block content %}
<!-- content here -->
{% endblock %}
```

**Status badges:**
```html
<span class="status-pill status-{{ status }}">{{ status|title }}</span>
```

---

## Known Issues

### Low Priority
- No CSRF protection on forms
- No rate limiting on login
- "Load More" buttons reload page (no AJAX pagination)

### Won't Fix (Demo)
- Email SMTP not configured (requires credentials)
- Weather in footer is placeholder

---

## Testing Checklist

Before demo, verify:
- [ ] Can create new job as estimator
- [ ] Can mark bid as won
- [ ] Can assign workcenters as foreman
- [ ] Can release to production
- [ ] Job appears on TV display
- [ ] Can put job on hold
- [ ] Hold shows on TV display
- [ ] Can schedule truck in shipping
- [ ] Truck shows on calendar
- [ ] Truck links to job correctly

---

*Last updated: January 8, 2026*
*See PLAN.md for complete specification*
