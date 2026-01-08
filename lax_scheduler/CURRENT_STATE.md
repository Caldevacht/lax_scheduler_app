# LaX Scheduler - Current State Documentation

**Generated:** January 8, 2026  
**Version:** Demo-Ready State  
**Status:** Functional for CEO Demo  

---

## Executive Summary

LaX Scheduler is a job tracking and operations management system for LaX Fabricating. This document captures the exact state of the application as of the January 8, 2026 demo.

---

## 1. Application Overview

| Item | Value |
|------|-------|
| Framework | Flask (Python) |
| Database | SQLite (`data/scheduler.db`) |
| Templates | 47 Jinja2 HTML files |
| Routes | 106 URL endpoints |
| Default Login | `admin` / `admin123` |
| Default Port | 5000 |

---

## 2. Working Features

### Core Job Management
| Feature | Status | Notes |
|---------|--------|-------|
| Create jobs | ✅ Working | Via `/job/new` |
| Edit jobs | ✅ Working | Foreman+ only |
| Delete/Archive jobs | ✅ Working | Foreman+ only |
| Job detail view | ✅ Working | Shows all info, workcenters, notes, files |
| Job list view | ✅ Working | Filterable by location |
| Job search | ✅ Working | By number, PO, description |

### Bid Workflow
| Feature | Status | Notes |
|---------|--------|-------|
| Bid status changes | ✅ Working | Pre-Bid → Bid Pending → Won/Lost |
| Draft job creation | ✅ Working | Management creates, Foreman approves |
| Draft review/approve | ✅ Working | Foreman reviews and releases |
| Draft reject | ✅ Working | Deletes draft |

### Production Workflow
| Feature | Status | Notes |
|---------|--------|-------|
| Release to production | ✅ Working | Foreman releases after bid won |
| Unrelease from production | ✅ Working | Pull back if needed |
| Material received tracking | ✅ Working | Manager marks received |
| Blueprint status | ✅ Working | None → Preliminary → Submitted → Approved → Revision |

### Hold System
| Feature | Status | Notes |
|---------|--------|-------|
| Job-level hold | ✅ Working | Puts entire job on hold |
| Job-level release | ✅ Working | Releases hold |
| Workcenter-level hold | ✅ Working | Hold specific workcenter |
| Workcenter-level release | ✅ Working | Release specific workcenter |
| Hold reason dropdown | ✅ Working | Fixed Jan 8 - uses (code, name) tuples |
| Custom hold reason | ✅ Working | Free text field |

### Workcenter Management
| Feature | Status | Notes |
|---------|--------|-------|
| Assign workcenters to job | ✅ Working | Foreman selects which WCs job needs |
| Station page (per workcenter) | ✅ Working | Shows queue for that workcenter |
| Start/Complete work | ✅ Working | Workers update status |
| Reset status | ✅ Working | Foreman can reset |
| Location filtering | ✅ Working | Filter by SG/WW/Both |

### TV Displays
| Feature | Status | Notes |
|---------|--------|-------|
| Management overview | ✅ Working | `/tv` - all jobs with status grid |
| Single workcenter display | ✅ Working | `/tv/workcenter/<name>` |
| Custom multi-workcenter boards | ✅ Working | 1-6 workcenters per board |
| Auto-refresh | ✅ Working | 30-second interval |
| TV board admin | ✅ Working | Create/edit/delete boards |

### Notes System
| Feature | Status | Notes |
|---------|--------|-------|
| Add note to job | ✅ Working | From job detail page |
| Add note from station | ✅ Working | Workcenter-specific notes |
| Resolve notes | ✅ Working | Mark as resolved |
| View notes | ✅ Working | On job detail page |

### File Management
| Feature | Status | Notes |
|---------|--------|-------|
| Upload files | ✅ Working | Multiple categories |
| View job files | ✅ Working | `/job/<id>/files` |
| Edit file metadata | ✅ Working | Category, description, target WC |
| Delete files | ✅ Working | Foreman+ only |
| Workcenter file view | ✅ Working | Files targeted to specific WC |
| QC photo gallery | ✅ Working | `/qc/photos` |

### Shipping Module
| Feature | Status | Notes |
|---------|--------|-------|
| Shipping dashboard | ✅ Working | Overview of all shipping activity |
| Bills of Lading (BoL) | ✅ Working | Create, edit, view, status updates |
| Carrier management | ✅ Working | Add/edit carriers |
| Vendor management | ✅ Working | Add/edit vendors with addresses |
| Galvanizing ship/receive | ✅ Working | Track outbound and return |
| Heat number tracking | ✅ Working | With change history |
| Shipping calendar | ✅ Working | `/shipping/calendar` |
| Truck scheduling | ✅ Working | Schedule, stops, jobs |

### Purchasing Module
| Feature | Status | Notes |
|---------|--------|-------|
| Purchasing dashboard | ✅ Working | PO overview and stats |
| Create PO | ✅ Working | With line items |
| Edit PO (draft only) | ✅ Working | Before submission |
| Submit PO | ✅ Working | Changes status |
| Receive items | ✅ Working | Partial delivery support |
| Delete PO (draft only) | ✅ Working | Foreman+ |

### Reports & Calendar
| Feature | Status | Notes |
|---------|--------|-------|
| Reports dashboard | ✅ Working | Stats, charts, analysis |
| Excel export | ✅ Working | Jobs, WC performance, POs |
| Calendar view | ✅ Working | Ship dates, PO deliveries, galv |

### Notifications
| Feature | Status | Notes |
|---------|--------|-------|
| In-app notifications | ✅ Working | Bell icon with count |
| Notification list | ✅ Working | View all, filter by type |
| Mark read | ✅ Working | Individual or all |
| Notification preferences | ✅ Working | Per-user settings |
| Email notifications | ⚠️ Configured | SMTP not tested |

### Admin Functions
| Feature | Status | Notes |
|---------|--------|-------|
| User management | ✅ Working | Create, edit users |
| Role assignment | ✅ Working | 7-tier system |
| Workcenter assignment | ✅ Working | For worker role |
| TV board management | ✅ Working | Configure displays |

---

## 3. Database Schema

### Tables (25 total)
| Table | Purpose |
|-------|---------|
| `users` | User accounts and authentication |
| `user_workcenters` | Worker-to-workcenter assignments |
| `jobs` | Main job records |
| `job_workcenters` | Job-to-workcenter assignments with status |
| `notes` | Notes attached to jobs |
| `customer_contacts` | Customer contact log |
| `audit_log` | Action history |
| `vendors` | Vendor/supplier records |
| `vendor_addresses` | Multiple addresses per vendor |
| `carriers` | Shipping carriers |
| `contacts` | Contacts for vendors/carriers |
| `scheduled_trucks` | Truck scheduling |
| `truck_stops` | Multi-stop routes |
| `truck_jobs` | Jobs on trucks |
| `bills_of_lading` | BoL records |
| `bol_jobs` | Jobs on BoLs |
| `galvanizing` | Galv tracking |
| `heat_numbers` | Heat number tracking |
| `heat_number_history` | Heat number changes |
| `tv_displays` | TV board configurations |
| `file_attachments` | Uploaded files |
| `file_links` | Cross-references for files |
| `purchase_orders` | PO headers |
| `po_line_items` | PO line items |
| `po_receipts` | Receipt records |
| `notifications` | User notifications |
| `notification_preferences` | Per-user notification settings |

---

## 4. User Roles (Implemented)

| Level | Role | Key Permissions |
|-------|------|-----------------|
| 7 | `admin` | Full access, system configuration |
| 6 | `foreman` | Edit jobs, set priority, release to production, assign workcenters, holds |
| 5 | `estimator` | Create jobs, change bid status |
| 4 | `project_manager` | Create/edit jobs, holds |
| 3 | `office` | Mark WC complete, upload files, notes |
| 3 | `shop_supervisor` | Same as office |
| 1 | `worker` | View assigned WC queue, notes |

**Legacy Aliases:** `management` → `project_manager`, `manager` → `project_manager`

---

## 5. Workcenters (19 total)

### Office Workcenters (Minnesota Only)
- Estimating/Sales
- Detailing
- Programming
- EPM
- Purchasing

### Office/Shop Workcenters
- Hardware (MN only)
- Quality Control (MN only)

### Shop Workcenters - Both Locations
- Shipping
- Python
- Plasma Table
- Saw
- Fabrication

### Shop Workcenters - Minnesota Only
- Dragon
- Clipper
- Brake
- Shear
- Sandblasting
- Paint

### Shop Workcenters - Wisconsin Only
- Vernon

---

## 6. Priority System (1-10 Scale)

| Level | Name | Description |
|-------|------|-------------|
| 10 | Emergency | Stop everything else |
| 9 | Critical | Top priority |
| 8 | Urgent | Very high priority |
| 7 | High | High priority |
| 6 | Above Normal | Above standard flow |
| 5 | Normal | Standard flow (DEFAULT) |
| 4 | Below Normal | Below standard flow |
| 3 | Low | Low priority |
| 2 | Very Low | Fill-in work |
| 1 | Backlog | No rush at all |

**Dashboard Thresholds:**
- Hot Jobs: Priority ≥ 9
- Rush Jobs: Priority ≥ 7

---

## 7. Bid Statuses

| Code | Display Name |
|------|--------------|
| `pre_bid` | Pre-Bid |
| `bid_pending` | Bid Pending |
| `won` | Won |
| `lost` | Lost |

---

## 8. Blueprint Statuses

| Code | Display Name |
|------|--------------|
| `none` | No Blueprints Yet |
| `preliminary` | Preliminary (Bid) Prints |
| `submitted` | Submitted for Customer Approval |
| `approved` | Customer Approved - Ready to Proceed |
| `revision` | Revision Requested |

---

## 9. Hold Reasons

| Code | Display Name |
|------|--------------|
| `customer_delay` | Customer Delay |
| `waiting_blueprints` | Waiting for Approved Blueprints |
| `machine_down` | Machine Down |
| `material_not_received` | Material Not Received |
| `awaiting_approval` | Awaiting Customer Approval |
| `site_issues` | Site Issues / Shipment Delayed |
| `prioritizing_other` | Prioritizing Another Job |
| `other` | Other (see notes) |

---

## 10. File Categories (18)

1. Bid Letters
2. Preliminary Blueprints
3. Approved Blueprints
4. Shop Drawings
5. NC Files / Program Files
6. Cut Lists
7. Buy Lists
8. Purchase Orders
9. Mill Certs
10. Paint Certs
11. Galvanizing Certs
12. Bills of Lading
13. Photos
14. Videos
15. Order Entry Cards
16. Generic PDFs
17. Excel Files
18. Other

---

## 11. All Routes (106)

### Authentication
- `GET/POST /login`
- `GET /logout`

### Dashboard
- `GET /` (home)

### Jobs (18 routes)
- `GET /jobs`
- `GET/POST /job/new`
- `GET /job/<id>`
- `GET/POST /job/<id>/edit`
- `POST /job/<id>/hold`
- `POST /job/<id>/release-hold`
- `POST /job/<id>/archive`
- `GET/POST /job/<id>/draft/review`
- `POST /job/<id>/draft/reject`
- `POST /job/<id>/blueprint-status`
- `POST /job/<id>/bid-status`
- `POST /job/<id>/release-production`
- `POST /job/<id>/unrelease-production`
- `POST /job/<id>/material-received`
- `POST /job/<id>/material-not-received`
- `POST /job/<id>/note`
- `POST /job/<id>/workcenter/<wc>/hold`
- `POST /job/<id>/workcenter/<wc>/release-hold`

### Notes
- `POST /note/<id>/resolve`

### Station/Workcenter
- `GET /station/<workcenter>`
- `POST /station/<workcenter>/update/<job_id>`
- `POST /station/<workcenter>/note/<job_id>`

### TV Displays
- `GET /tv`
- `GET /tv/workcenter/<workcenter>`
- `GET /tv/board/<board_id>`

### Admin
- `GET /admin/tv-boards`
- `GET/POST /admin/tv-board/new`
- `GET/POST /admin/tv-board/<id>/edit`
- `POST /admin/tv-board/<id>/delete`
- `GET /admin/users`
- `GET/POST /admin/user/new`
- `GET/POST /admin/user/<id>/edit`

### Search
- `GET /search`

### Shipping (30+ routes)
- `GET /shipping` (dashboard)
- `GET /shipping/bol`
- `GET/POST /shipping/bol/new`
- `GET /shipping/bol/<id>`
- `GET/POST /shipping/bol/<id>/edit`
- `POST /shipping/bol/<id>/status`
- `POST /shipping/bol/<id>/enter-stock`
- `GET/POST /shipping/galv/ship/<job_id>`
- `GET/POST /shipping/galv/receive/<galv_id>`
- `GET /shipping/carriers`
- `GET/POST /shipping/carrier/new`
- `GET/POST /shipping/carrier/<id>/edit`
- `GET /shipping/carrier/<id>/contacts`
- `GET/POST /shipping/carrier/<id>/contact/new`
- `GET/POST /shipping/vendor/new`
- `GET/POST /shipping/vendor/<id>/edit`
- `GET /shipping/vendor/<id>/contacts`
- `GET/POST /shipping/vendor/<id>/address/new`
- `GET/POST /shipping/vendor/address/<id>/edit`
- `POST /shipping/vendor/address/<id>/default`
- `GET/POST /shipping/vendor/<id>/contact/new`
- `GET /shipping/heat-numbers`
- `GET/POST /shipping/heat-number/new`
- `GET/POST /shipping/heat-number/<id>/edit`
- `GET /shipping/heat-number/<id>/history`
- `GET /shipping/bol/<id>/heat-numbers`
- `GET /shipping/calendar`
- `GET /shipping/trucks`
- `GET/POST /shipping/truck/schedule`
- `GET /shipping/truck/<id>`
- `GET/POST /shipping/truck/<id>/edit`
- `POST /shipping/truck/<id>/status`
- `POST /shipping/truck/<id>/delete`
- `POST /shipping/truck/<id>/add-job`
- `POST /shipping/truck/<id>/remove-job/<job_id>`
- `POST /shipping/truck/<id>/add-stop`
- `POST /shipping/truck/stop/<id>/status`
- `POST /shipping/truck/stop/<id>/delete`

### Files
- `GET/POST /files/upload`
- `GET /job/<id>/files`
- `GET/POST /files/<id>/edit`
- `POST /files/<id>/delete`
- `GET /workcenter/<wc>/files`

### QC Photos
- `GET /qc/photos`
- `GET/POST /qc/photos/upload`
- `GET /job/<id>/qc-photos`

### Purchasing
- `GET /purchasing`
- `GET/POST /purchasing/po/new`
- `GET /purchasing/po/<id>`
- `GET/POST /purchasing/po/<id>/edit`
- `POST /purchasing/po/<id>/submit`
- `GET/POST /purchasing/po/<id>/receive`
- `POST /purchasing/po/<id>/delete`
- `GET /job/<id>/purchasing`

### Reports & Calendar
- `GET /reports`
- `GET /reports/export`
- `GET /calendar`

### Notifications
- `GET /notifications`
- `POST /notifications/<id>/read`
- `POST /notifications/mark-all-read`
- `POST /notifications/<id>/delete`
- `GET/POST /notifications/preferences`

### API Endpoints
- `GET /api/job/<id>/notes`
- `GET /api/job/<id>/files`
- `GET /api/notifications/count`
- `GET /api/notifications/recent`
- `GET /api/trucks/upcoming`
- `GET /api/truck/<id>/jobs`

---

## 12. Templates (47 files)

| Category | Templates |
|----------|-----------|
| Core | `base.html`, `login.html`, `home.html`, `error.html` |
| Jobs | `job_list.html`, `job_detail.html`, `job_form.html` |
| Station | `station.html` |
| TV | `tv_display.html` |
| Admin | `admin_users.html`, `admin_user_form.html`, `admin_tv_boards.html`, `admin_tv_board_form.html` |
| Shipping | `shipping_dashboard.html`, `shipping_calendar.html`, `bol_list.html`, `bol_detail.html`, `bol_form.html`, `galv_ship.html`, `galv_receive.html`, `carrier_list.html`, `carrier_form.html`, `vendor_form.html`, `address_form.html`, `contact_form.html`, `heat_number_list.html`, `heat_number_form.html`, `heat_number_history.html`, `truck_list.html`, `truck_detail.html`, `truck_form.html`, `truck_schedule.html` |
| Files | `file_upload.html`, `file_list.html`, `file_edit.html`, `workcenter_files.html` |
| QC | `qc_photos.html`, `qc_photo_upload.html` |
| Purchasing | `purchasing_dashboard.html`, `po_form.html`, `po_detail.html`, `po_receive.html` |
| Other | `search.html`, `reports.html`, `calendar.html`, `notifications.html`, `notification_preferences.html` |

---

## 13. Known Limitations

### Not Implemented (from PLAN.md)
1. **Per-workcenter priority override** - Only global job priority exists
2. **Fabrication sub-statuses** - No Assembly/Welding toggles
3. **Note acknowledgment tracking** - Notes exist but no ACK timestamps
4. **Lost bid archive search** - Lost bids archived but no dedicated search
5. **Workcenter dependency enforcement** - Dependencies defined but not strictly enforced in UI

### Configuration Needed
1. **Email SMTP** - Configured in config but not tested
2. **File storage migration** - New structured storage defined but using legacy folder

### Character Encoding
- Some emoji/special characters may display incorrectly (UTF-8 issues in templates)

---

## 14. File Structure

```
lax_scheduler/
├── app.py              # Main Flask app (4900+ lines, 106 routes)
├── config.py           # Configuration, constants, workcenter lists
├── models.py           # Database models and helpers
├── migrate_db.py       # Database migration script
├── PLAN.md             # Original specification
├── CLAUDE.md           # Quick reference for development
├── CURRENT_STATE.md    # This file
├── data/
│   └── scheduler.db    # SQLite database
├── static/
│   └── uploads/        # Uploaded files
├── file_storage/       # New structured storage (not yet used)
│   ├── jobs/
│   ├── trucks/
│   └── general/
└── templates/          # 47 Jinja2 templates
```

---

## 15. How to Run

```bash
cd C:\Users\jonathanwood\Documents\lax_scheduler
python app.py
```

Access at: http://localhost:5000

Default login: `admin` / `admin123`

---

## 16. Demo Flow (January 8, 2026)

1. Login as admin
2. Show dashboard with stats (hot/rush jobs)
3. Create new job (show draft workflow if management role)
4. Change bid status to Won
5. Assign workcenters to job
6. Release to production
7. Show job appearing on TV display
8. Put job on hold (show dropdown working)
9. Show hold reflected on TV display
10. Release hold
11. Navigate to station page
12. Mark work started/complete
13. Show shipping calendar
14. Show reports dashboard

---

*Document generated from code analysis. Reflects actual implemented state, not aspirational features.*
