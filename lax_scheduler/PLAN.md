# LaX Scheduler - Project Plan

**Version:** 2.0  
**Last Updated:** January 7, 2026  
**Author:** Jonathan Wood  
**Status:** In Development  
**Deadline:** January 31, 2026 (Full Functionality)  
**Presentation:** February 2, 2026  
**Demo Deadline:** January 8, 2026 at 11:00 AM CST  

---

## Executive Summary

LaX Scheduler is a custom-built operations management system designed to replace paper travelers and provide real-time visibility into job status across all workcenters at LaX Fabricating. The system tracks jobs from bid through shipment across two locations (Spring Grove, MN and Westby, WI) with 200+ simultaneous jobs and up to 250 concurrent users.

---

## 1. Core Purpose

### Primary Goals
1. Allow the Foreman to organize 200+ simultaneous jobs and designate work tasks for each workcenter
2. Track each stage of a job from bid invitation through shipment
3. Provide centralized storage for job-related files (blueprints, programs, photos, certs, BOLs)
4. Enable real-time visibility via TV displays and management dashboards
5. Support two locations working on shared jobs simultaneously

### Business Context
- Steel fabrication company (cutting, drilling, welding, painting, galvanizing)
- Job sizes range from 1,000 lbs (small ladders) to 1,000,000+ lbs (car plants, bridges)
- Two locations: Spring Grove, MN (primary) and Westby, WI (growth location)
- Rapid growth: $7M (2023) → $12M (2024) → $17M (2025) → $9M booked Q1 2026
- Must scale to 250+ users as company expands

---

## 2. Job Number Structure

### Format: `YYXXX-SS-TTT`

| Segment | Description | Example |
|---------|-------------|---------|
| YY | Year (2-digit) | 26 = 2026 |
| XXX | Sequential bid number for the year | 001-999 |
| SS | Shipment number (shipping only) | 01-99, 00 = final |
| TTT | Type suffix | 000, 200, 500, 800, 900 |

### Type Suffixes
- **000** - Standard job / final shipment
- **200** - Change order (creates NEW separate job entry linked to parent)
- **500** - Rework / scrap correction
- **800** - Shipping to vendor (galvanizer, subcontractor)
- **900** - Shipping to job site

### Rules
- Base 5 digits (YYXXX) assigned at bid creation, never changes
- Job numbers persist even if bid is lost
- Change orders (200) are tracked as separate jobs through full lifecycle
- Shipping suffixes (SS-TTT) only used at end of process for BOL tracking
- Multiple suffix types CAN occur simultaneously on same base job

---

## 3. Job Lifecycle

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              SALES PHASE                                     │
│                         (Estimator/Sales owns)                               │
├─────────────────────────────────────────────────────────────────────────────┤
│  Pre-Bid → Bid Pending → Won / Lost                                          │
│                            │      │                                          │
│                            │      └─→ Archive (searchable separately)        │
│                            ▼                                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                         PREPRODUCTION PHASE                                  │
│                    (Office owns, Foreman monitors)                           │
├─────────────────────────────────────────────────────────────────────────────┤
│  Won                                                                         │
│   │                                                                          │
│   ├─→ [Customer Approved Blueprints Required - GATE]                         │
│   │                                                                          │
│   ├─→ Detailing (if needed) ──┬──→ Programming ──→ EPM ──→ Purchasing        │
│   │                           │         │                      │             │
│   └─→ Programming ────────────┘         │                      │             │
│         (parallel if no detailing)      ▼                      ▼             │
│                                    Cut/Buy Lists          Material Ordered   │
│                                                                │             │
│                                                                ▼             │
│                                              Shipping (Receiving) enters EPM │
│                                                                │             │
│                                                                ▼             │
│                                              Foreman notified, assigns WCs   │
├─────────────────────────────────────────────────────────────────────────────┤
│                          PRODUCTION PHASE                                    │
│                          (Foreman owns)                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│  [Material Received + Foreman Release]                                       │
│        │                                                                     │
│        ▼                                                                     │
│   ┌─────────────────────────────────────┐                                    │
│   │ CUTTING (any/all, per job needs):   │                                    │
│   │  • Python                           │                                    │
│   │  • Plasma Table                     │                                    │
│   │  • Saw                              │                                    │
│   │  • Vernon (Westby only)             │                                    │
│   └─────────────┬───────────────────────┘                                    │
│                 │                                                            │
│        ┌────────┴────────┐                                                   │
│        ▼                 ▼                                                   │
│   Brake/Shear      Dragon/Clipper                                            │
│   (if needed)      (drilling/punching)                                       │
│        │                 │                                                   │
│        └────────┬────────┘                                                   │
│                 ▼                                                            │
│           Fabrication                                                        │
│           (sub-statuses: Assembly, Welding)                                  │
│                 │                                                            │
│                 ▼                                                            │
│           Sandblasting                                                       │
│                 │                                                            │
│        ┌────────┴────────┐                                                   │
│        ▼                 ▼                                                   │
│   Galvanizing        Paint (MN only)                                         │
│   (via Shipping)         │                                                   │
│        │                 │                                                   │
│        └────────┬────────┘                                                   │
│                 ▼                                                            │
│           Hardware (packaging)                                               │
│                 │                                                            │
│                 ▼                                                            │
│              QC ──→ Ready to Ship                                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                          SHIPPING PHASE                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│  Ready to Ship → Shipped → Job Complete                                      │
│                           (approved by Foreman/PM/Estimator)                 │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Critical Gates
1. **Customer Approved Blueprints** - Nothing proceeds until received
2. **Programming Complete** - Cutting workcenters cannot start until NC files exist
3. **Material Received** - Shop cannot start until steel arrives
4. **Foreman Release** - Foreman explicitly assigns workcenters and releases to production
5. **QC Approval** - Required before shipping

### Parallel Operations
- Detailing and Programming can run in parallel (if detailing not needed)
- All cutting workcenters can run in parallel
- Both locations can work same job simultaneously
- Hardware can complete any time after purchasing, before QC

---

## 4. Workcenters

### Complete List by Location

| Workcenter | Minnesota | Wisconsin | Category | Notes |
|------------|:---------:|:---------:|----------|-------|
| Estimating/Sales | ✓ | | Office | Entry point, bid management |
| Detailing | ✓ | | Office | Creates shop drawings for customer approval |
| Programming | ✓ | | Office | Creates NC files, SolidWorks, STEP, NC1 |
| EPM | ✓ | | Office | TEKLA - parts management, cut/buy lists |
| Purchasing | ✓ | | Office | PO management, material ordering |
| Hardware | ✓ | | Office/Shop | Nuts, bolts, packaging for shipment |
| Quality Control | ✓ | | Office/Shop | Parallel throughout, final approval before ship |
| Shipping | ✓ | ✓ | Both | Receiving, outbound, galv tracking, BOLs |
| Python | ✓ | ✓ | Shop | Laser cutting |
| Plasma Table | ✓ | ✓ | Shop | Plasma cutting |
| Saw | ✓ | ✓ | Shop | Standard cutting |
| Fabrication | ✓ | ✓ | Shop | Has sub-statuses: Assembly Complete, Welding Complete (Foreman configurable per job) |
| Dragon | ✓ | | Shop | Plasma cutter for pipe, holes, designs |
| Clipper | ✓ | | Shop | Steel press cutter/punch for angles |
| Brake | ✓ | | Shop | Bending |
| Shear | ✓ | | Shop | Cutting |
| Vernon | | ✓ | Shop | Pipe cutting, shaped cuts (Westby only) |
| Sandblasting | ✓ | | Shop | Surface prep before paint/galv |
| Paint | ✓ | | Shop | Final finish (Minnesota only) |

### Workcenter Queue Logic
- **Default Sort:** Current ship date
- **Automatic:** Jobs appear when upstream dependencies complete
- **Override:** Foreman can manually release jobs to any station, bypassing dependencies
- **Priority System:**
  - **Global Job Priority (1-10):** Overall job urgency, set by Foreman
  - **Per-Workcenter Priority Override (1-10):** Foreman can override priority for a specific workcenter on a specific job
  - **Example:** Job has global priority 2 (ships in 6 months), but Foreman sets Python priority to 9 because material must be cut today due to shipping constraints
  - Default sort: Ship date, then global priority, then workcenter override if set

### Workcenter Assignment
- Jobs start with NO workcenters assigned
- Foreman assigns required workcenters after bid is won and handoff received
- Assignment can change throughout job lifecycle
- Not every job needs every workcenter

---

## 5. Locations

| Code | Location | Role |
|------|----------|------|
| SG | Spring Grove, Minnesota | Primary - all office functions, paint, most finish work |
| WW | Westby, Wisconsin | Growth location, production overflow, Vernon unique |
| SG+WW | Both | Jobs worked at both locations simultaneously |

### Multi-Location Rules
- Foreman decides which location(s) handle each job
- Assignment happens after bid won, can change mid-production
- Both Pythons can run same job with different cut lists
- Material may ship between locations (tracked via Shipping)
- Most jobs return to Minnesota for finish work (Paint)
- All office functions are Minnesota-based

---

## 6. Permission Tiers

| Level | Role | Permissions |
|-------|------|-------------|
| 7 | Admin | Full access, system configuration |
| 6 | Foreman | Edit jobs, set priority (global + per-WC), release to production, put on hold, delete jobs, assign workcenters, see all notes, approve job complete |
| 5 | Estimator/Sales Manager | Create jobs, change bid status (Pre-Bid/Pending/Won/Lost), suggest priority with explanation, see all notes |
| 4 | Project Managers | Create jobs, edit jobs, suggest priority with explanation, put on hold, see all notes, approve job complete |
| 3 | Office Workers | Mark their workcenter complete, upload files, send notes, view all jobs |
| 3 | Shop Floor Supervisors | Same as Office Workers (different title for morale) |
| 1 | Regular Employees | View their workcenter queue only, send notes to foreman/supervisor |

### Permission Details

| Action | Admin | Foreman | Estimator | PM | Office/Shop | Employee |
|--------|:-----:|:-------:|:---------:|:--:|:-----------:|:--------:|
| Create jobs | ✓ | | ✓ | ✓ | | |
| Edit jobs | ✓ | ✓ | | ✓ | | |
| Delete jobs | ✓ | ✓ | | | | |
| Set global priority (1-10) | ✓ | ✓ | suggest | suggest | | |
| Set per-workcenter priority | ✓ | ✓ | | | | |
| Release to production | ✓ | ✓ | | | | |
| Assign workcenters | ✓ | ✓ | | | | |
| Put job on hold | ✓ | ✓ | | ✓ | | |
| Release hold | ✓ | ✓ | | ✓ | | |
| Change bid status | ✓ | | ✓ | | | |
| Mark WC complete | ✓ | ✓ | | | ✓ | |
| Upload files | ✓ | ✓ | ✓ | ✓ | ✓ | |
| View all jobs | ✓ | ✓ | ✓ | ✓ | ✓ | |
| View WC queue only | | | | | | ✓ |
| Send notes | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ (to foreman/supervisor) |
| See all notes | ✓ | ✓ | ✓ | ✓ | | |
| Approve job complete | ✓ | ✓ | ✓ | ✓ | | |
| Archive lost bids | ✓ | | ✓ | | | |

---

## 7. Bid Phase Workflow

### Statuses
1. **Pre-Bid** - Estimator created bid, working on estimate
2. **Bid Pending** - Submitted to customer, awaiting response (covers negotiation/revision)
3. **Won** - Bid accepted, triggers handoff to Foreman
4. **Lost** - Bid rejected, archived and hidden from main views

### Workflow
1. Estimator receives invite (email, phone, personal contact)
2. Estimator creates job with base number (YYXXX), status = Pre-Bid
3. Estimator attaches preliminary blueprints from customer
4. Estimator completes estimate, CEO approves
5. Status → Bid Pending (submitted to customer)
6. Customer responds:
   - **Won:** Estimator marks Won, creates handoff package for Foreman
   - **Lost:** Estimator marks Lost, job archived

### Lost Bid Handling
- Archived immediately, hidden from all standard views
- Searchable via dedicated archive search page
- Accessible by: Foreman, Estimator, PMs
- Data retained on server for auditing

### Handoff Package (Bid Won → Foreman)
- Customer name, job description
- Original ship date commitment
- Approved drawings (if received) OR note that detailing required
- Any special requirements/notes

---

## 8. Hold System

### Hold Reasons (Standardized + Other)
1. Customer Delay
2. Waiting for Approved Blueprints
3. Machine Down
4. Material Not Received
5. Awaiting Customer Approval
6. Site Issues / Shipment Delayed
7. Prioritizing Another Job
8. Other (free text required)

### Hold Rules
- Binary status (On Hold / Active) with required reason
- Jobs can be partially active (some workcenters on hold, others working)
- Only Foreman and PMs can place/release holds
- Hold always includes free-text notes option
- Hold status visible on all displays

---

## 9. Notes System

### Rules
- Notes ALWAYS attached to a job (no job-less notes)
- Can target: All users, specific workcenter, or multiple workcenters
- Requires acknowledgment (timestamp + station visible)
- Foreman and PMs see ALL notes regardless of target

### Acknowledgment
- Visible indicator: "Station X acknowledged at [timestamp]"
- Only Foreman/PMs can see who has/hasn't acknowledged

### Example Use Cases
- Cutting → Welding: "Beam #4 had mill defect, check before welding"
- Foreman → All: "Customer visiting Thursday, clean up stations"
- Shipping → Purchasing: "Order incorrect, missing 10 pieces"

---

## 10. TV Displays

### Requirements
- Support for 10+ simultaneous displays
- Auto-refresh every 15-60 seconds
- Jobs drop off immediately when marked complete

### Display Types

#### Management View
- All jobs visible
- Sortable by: Job number, ship date, customer
- Filterable by: Location, status, customer
- Click to expand job details (interactive)
- Scrollable or "Load More" pagination
- Shows: Job #, Name, Location, workcenter status, hold status, completion status

#### Workcenter TV Display
- 1-7 columns showing assigned workcenters
- View only (not interactive)
- Shows job queue with priority order
- Shows which upstream workcenters are blocking

#### Workcenter Page (Interactive)
- Same view as TV display
- Users can interact: mark complete, upload files, view details
- Drag-and-drop file upload
- Access to relevant files (blueprints, cut lists, etc.)

### Configuration
- Admin can assign which workcenters appear on which TV
- Displays can be reconfigured as shop layout changes
- Each location can have different display configurations

---

## 11. File Storage

### File Categories
1. Bid Letters
2. Preliminary Blueprints (from customer)
3. Approved Blueprints (final)
4. Shop Drawings (from Detailing)
5. NC Files / Program Files
6. Cut Lists
7. Buy Lists
8. Purchase Orders
9. Mill Certs
10. Paint Certs
11. Galvanizing Certs
12. Bills of Lading (BOL)
13. Photos
14. Videos
15. Order Entry Cards
16. Generic PDFs
17. Excel Files
18. Other

### Structure
- One folder per job
- Files categorized by type within job folder
- Each file unique to its job # (no sharing across jobs)

### Access Matrix (TBD - implement per workcenter needs)
- Everyone can view blueprints
- Programming files: Programming, cutting workcenters
- Paint info: Paint workcenter
- Certs: QC, Purchasing, Shipping
- BOLs: Shipping, Purchasing, PMs
- Photos/Videos: Shipping, Paint, QC

### Export
- Excel export of job information with timestamps, notes, general info

---

## 12. Shipping Workcenter (Complex)

### Tracking Types
1. **Incoming Raw Materials** - From vendors
2. **Outgoing to Customers** - Final shipments
3. **Outgoing to Subcontractors** - Galvanizing, etc.
4. **Outgoing to Sister Location** - SG ↔ WW transfers
5. **Incoming from Subcontractors** - Galv returns
6. **Incoming from Sister Location** - WW → SG returns
7. **Returns** - Customer returns, shipping errors

### Galvanizing Workflow
- Track outgoing to galvanizer (which vendor, BOL, date)
- Track expected return date
- Track incoming return (condition, weight, date)
- Galv cert storage

### Key Functions
- Display board with incoming/outgoing trucks
- Calendar view of scheduled shipments
- Mark "Material Received" → triggers Foreman notification
- Enter received material into EPM (stock system)
- Store all BOLs
- Track by job which pieces received

---

## 13. Purchasing Workcenter (Complex)

### Key Functions
- Create and track Purchase Orders
- PO linked to specific job (or stock for common items)
- Track partial deliveries
- Notify Shipping of upcoming deliveries
- Store Mill Certs, Paint Certs, Galv Certs

### Special Items (Separate Tracking)
- **Bar Grating** - Subcontracted, purchased at end
- **Anchor Bolts** - Often purchased first or last
- **Hardware** - May be early or late

### PO Workflow
1. EPM creates buy list
2. Purchasing creates PO from buy list
3. PO submitted to vendor
4. Partial deliveries tracked (receipt by receipt)
5. Shipping receives, marks items received
6. Purchasing notified of receipt
7. Material entered into EPM stock

---

## 14. Quality Control

### Role
- Parallel to entire process after bid won
- Final gate before shipping
- Must approve "Ready to Ship" status

### Storage Requirements
- Mill Certs
- Paint Certs
- Galvanizing Certs
- Photos (all stages)
- Videos
- Country of origin documentation (Buy America compliance)

---

## 15. Technical Requirements

### Current Stack
- **Backend:** Python 3.x, Flask
- **Database:** SQLite (local file)
- **Frontend:** HTML/CSS inline, JavaScript
- **Server:** Windows desktop (development)

### Production Requirements
- Dedicated server ($1,500-5,000 budget)
- Network accessible from both locations
- Support 250 concurrent users
- 10+ TV displays running simultaneously
- Auto-refresh 15-60 seconds

### Future Vision
- Employee portal accessible via company website
- Integration with Cut/Buy List Generator app (separate development)
- Mobile-responsive for tablets on shop floor

---

## 16. Demo Requirements (January 8, 2026)

### Demo Flow
1. Explain what the app does
2. Explain why we need it
3. Explain how it works
4. Walk CEO through creating a job start to finish
5. Demonstrate hold functionality
6. Show 5 pre-loaded jobs at various stages
7. Show Foreman assigning workcenters, auto-update
8. Explain how different users interact
9. Walk through complete job lifecycle
10. Demonstrate TV displays
11. Show management dashboard
12. Show workcenter pages
13. Run demo from boardroom with server in office
14. Present server requirements
15. Present timeline to January 31 completion

### Pre-Loaded Demo Jobs

**Job 26001 - Pre-Bid**
- Customer: Acme Construction
- Description: Warehouse expansion steel package
- Status: Pre-Bid
- Ship Date: TBD

**Job 26002 - In Programming**
- Customer: Midwest Manufacturing
- Description: Equipment platform and stairs
- Status: Won
- Workcenters Complete: Estimating, Detailing
- Workcenters In Progress: Programming
- Workcenters Not Started: EPM, Purchasing, all shop

**Job 26003 - Material Arriving**
- Customer: City of Rochester
- Description: Pedestrian bridge components
- Status: Won, in Preproduction
- Workcenters Complete: Estimating, Detailing, Programming, EPM, Purchasing
- Workcenters In Progress: Shipping (receiving)
- Workcenters Not Started: All shop (waiting on material)

**Job 26004 - In Fabrication (Partial Hold)**
- Customer: CarMax
- Description: EV charging station  
- Status: Won, in Production
- Workcenters Complete: All cutting (Python, Saw)
- Workcenters In Progress: Fabrication
- Workcenters On Hold: Assembly waiting for customer custom parts
- Hold Reason: Awaiting Customer Approval

**Job 26005 - Ready to Ship**
- Customer: Target Distribution
- Description: Loading dock steel
- Status: Won, ready for QC
- Workcenters Complete: All shop work, Paint
- Workcenters In Progress: QC (final approval)
- Ready for: QC sign-off, then shipping

---

## 17. Timeline

### January 7-8: MVP Demo (DEADLINE: Jan 8, 11:00 AM CST)
- [ ] Job creation workflow complete
- [ ] Workcenter assignment by Foreman
- [ ] Hold/release functionality
- [ ] TV display (management view)
- [ ] TV display (workcenter columns)
- [ ] Auto-refresh working
- [ ] 5 demo jobs loaded
- [ ] Basic notes system
- [ ] **DEMO: January 8, 2026 at 11:00 AM CST**

### Week 1 Remainder (Jan 9-10): Post-Demo Stabilization
- [ ] Fix any bugs discovered during demo
- [ ] Address CEO feedback
- [ ] Begin individual user authentication

### Week 2 (Jan 13-17): Core Stabilization
- [ ] User authentication (individual logins, not just foreman password)
- [ ] Role-based permissions enforced
- [ ] All 7 permission tiers working
- [ ] Workcenter dependencies automatic
- [ ] Priority system (global + per-workcenter)
- [ ] Suggested priority workflow

### Week 3 (Jan 20-24): Specialized Workcenters
- [ ] Shipping dashboard (incoming/outgoing tracking)
- [ ] Purchasing dashboard (PO management)
- [ ] Galvanizing tracking via Shipping
- [ ] File upload/download per workcenter
- [ ] File categorization
- [ ] BOL generation/storage

### Week 4 (Jan 27-31): Polish & Full Deployment
- [ ] All workcenters functional
- [ ] Both locations connected
- [ ] 10 TV displays configured
- [ ] QC workflow complete
- [ ] Lost bid archive search
- [ ] Excel export functionality
- [ ] Testing with real jobs
- [ ] **Full System Complete: January 31**

### February 2: Full Staff Presentation
- [ ] All relevant staff trained
- [ ] CEO walkthrough
- [ ] Go-live plan established

---

## 18. Known Issues (Current Codebase)

### Critical (Fix Before Demo)
1. `app.secret_key` line 15 runs before `app` is defined
2. Character encoding issues (â€" appearing instead of dashes)
3. Station page has duplicated variable definitions

### Medium Priority
1. Some routes reference `db` without defining it in scope
2. No CSRF protection on forms
3. No rate limiting on login attempts
4. Email SMTP config not tested

### Low Priority
1. "Load More" buttons just reload page (no pagination)
2. Reply form JavaScript not fully implemented
3. Note resolve endpoint not defined
4. Weather in footer is hardcoded

---

## 19. Success Metrics

### Immediate (MVP)
- [ ] Zero lost paper travelers
- [ ] 100% of jobs trackable in system
- [ ] Foreman can see all job status in one view
- [ ] Workers can update status in <30 seconds

### Short-Term (3 months)
- [ ] 50% reduction in "where is this job?" questions
- [ ] All rush jobs visible to everyone immediately
- [ ] Ship dates visible and accurate

### Long-Term (6-12 months)
- [ ] On-time delivery rate tracked and improving
- [ ] Bottlenecks identified and addressed
- [ ] Labor hours per job tracked
- [ ] Employee portal adopted for daily use

---

## Appendix A: Workcenter Dependencies Matrix

| Workcenter | Depends On | Can Run Parallel With |
|------------|------------|----------------------|
| Estimating/Sales | Nothing | - |
| Detailing | Bid Won + Customer Approved Blueprints | Programming (if no detailing needed) |
| Programming | Detailing OR Customer Approved Blueprints | Detailing |
| EPM | Programming complete | - |
| Purchasing | EPM complete (has buy list) | - |
| Shipping (Receiving) | Purchasing ordered | - |
| Python | Material received + Foreman release | Saw, Plasma, Vernon |
| Saw | Material received + Foreman release | Python, Plasma, Vernon |
| Plasma Table | Material received + Foreman release | Python, Saw, Vernon |
| Vernon | Material received + Foreman release | Python, Saw, Plasma |
| Dragon | Cutting complete | Clipper, Brake, Shear |
| Clipper | Cutting complete | Dragon, Brake, Shear |
| Brake | Cutting complete | Dragon, Clipper, Shear |
| Shear | Cutting complete | Dragon, Clipper, Brake |
| Fabrication | Cutting + Drilling complete | - |
| (Assembly sub-status) | Part of Fabrication | Welding sub-status |
| (Welding sub-status) | Part of Fabrication | Assembly sub-status |
| Sandblasting | Fabrication complete | - |
| Galvanizing | Sandblasting complete (via Shipping) | Paint (mutually exclusive per part) |
| Paint | Sandblasting OR Galv complete | - |
| Hardware | Purchasing complete | Any (before QC) |
| QC | Parallel throughout, final approval at end | - |
| Shipping (Outbound) | QC approved | - |

---

## Appendix B: Hold Reasons

1. Customer Delay
2. Waiting for Approved Blueprints
3. Machine Down
4. Material Not Received
5. Awaiting Customer Approval
6. Site Issues / Shipment Delayed
7. Prioritizing Another Job
8. Other (requires explanation)

---

## Appendix C: File Categories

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

## Appendix D: Server Recommendation

### Option 1: Dedicated Windows Server ($1,500-2,500)
- Windows Server 2022 or Windows 11 Pro
- Intel i5/i7 or AMD Ryzen 5/7
- 16-32GB RAM
- 500GB+ SSD
- Run Flask with Waitress or Gunicorn (via WSL)
- SQLite sufficient for 250 users with proper indexing

### Option 2: Linux Server ($1,500-3,000)
- Ubuntu Server 22.04 LTS
- Same hardware specs
- Run Flask with Gunicorn + Nginx
- Better performance, more scalable

### Network Requirements
- Static internal IP
- Port forwarding or VPN for Wisconsin access
- Consider Tailscale or ZeroTier for easy secure access between locations

### Future Scale (if needed)
- PostgreSQL instead of SQLite
- Redis for caching/sessions
- Load balancer if >500 concurrent users

---

*Document maintained by Jonathan Wood. Last updated January 7, 2026.*
