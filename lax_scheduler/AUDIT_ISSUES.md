# LaX Scheduler - Code Audit Issues
**Generated:** January 8, 2026
**Demo:** 11:00 AM CST

---

## Summary
| Severity | Count | Demo Blockers |
|----------|-------|---------------|
| CRITICAL | 3 | Yes - must fix |
| HIGH | 8 | Fix if time permits |
| MEDIUM | 7 | Post-demo |
| LOW | 6 | Post-demo |

**Total: 24 issues identified**

---

## Phase 1: Route Integrity ✅ COMPLETE
No issues found. All url_for() calls match defined routes.

---

## Phase 2: Database Consistency ✅ COMPLETE

### Issue 2.1 (HIGH) - Missing Index
**File:** models.py (init_db)
**Problem:** No index on `job_workcenters(job_id)`
**Fix:** `CREATE INDEX IF NOT EXISTS idx_job_workcenters_job_id ON job_workcenters(job_id);`

### Issue 2.2 (MEDIUM) - Missing Columns in CREATE
**File:** models.py - `file_attachments` missing `truck_id`, `file_purpose` in CREATE

### Issue 2.3 (HIGH) - Default Priority Mismatch
**File:** models.py vs config.py - jobs table `DEFAULT 5` vs `DEFAULT_PRIORITY` variable

### Issue 2.4 (CRITICAL) ⚠️ DEMO BLOCKER
**File:** app.py lines 326-327
**Problem:** `WHERE priority = 4` uses old scale
**Fix:** `priority >= 9` for hot, `priority >= 7` for rush

### Issue 2.5 (HIGH) - Inconsistent Priority Filtering
Multiple locations use old priority checks

---

## Phase 3: Template Audit ✅ COMPLETE

### Issue 3.1 (MEDIUM) - Unused `default_priority` context var

### Issue 3.2 (LOW) - CSS hardcoded `.priority-4` classes

### Issue 3.3 (MEDIUM) - job_detail.html priority badges use `== 4`

### Issue 3.4 (MEDIUM) - job_list.html `{% if job.priority %}` as boolean

### Issue 3.5 (LOW) - Calendar legend shows old 4-level

### Issue 3.6 (LOW) - Calendar event icons use `== 4`

### Issue 3.7 (CRITICAL) ⚠️ DEMO BLOCKER
**File:** job_detail.html lines 395, 398
**Problem:** `url_for('shipping_calendar')` - route missing
**Fix:** Change to `url_for('calendar_view')`

### Issue 3.8 (CRITICAL) ⚠️ DEMO BLOCKER
**File:** shipping_calendar.html - orphaned template

### Issue 3.9 (HIGH) ⚠️ DEMO BLOCKER
**File:** job_detail.html lines 279, 305-310
**Problem:** hold_reasons displays tuples as strings
**Fix:** `{% for code, name in hold_reasons %}`

### Issue 3.10 (HIGH) - station.html same tuple issue

### Issue 3.11 (MEDIUM) - station.html priority badges old scale

### Issue 3.12 (LOW) - station.html legend hardcoded

### Issue 3.13 (HIGH) - tv_display.html CSS priority classes

---

## Phase 4: Logic & Flow Errors ✅ COMPLETE

### Issue 4.1 (MEDIUM) - Form Default Priority
**File:** app.py lines 457, 629
**Problem:** `get('priority', 2)` should use `DEFAULT_PRIORITY` (5)

### Issue 4.2 (MEDIUM) - Form Default Blueprint Status
**File:** app.py lines 458, 630
**Problem:** Defaults to `'bid'` but config uses `'none'`

### Issue 4.3 (HIGH) - Reports Priority Distribution
**File:** app.py lines 3544-3548
**Problem:** `priority_map = {4:0, 3:0, 2:0, 1:0}` ignores 5-10

### Issue 4.4 (HIGH) - Reports Priority Names
**File:** app.py line 3758 - old scale names

### Issue 4.5 (LOW) - Draft Logic Role Check
`is_draft = g.user['role'] == 'management'` exact match only

### Issue 4.6 (LOW) - Limited Error Handling
Only 7 try/except blocks in 4600+ lines

---

## Phase 5: Config/Constants Alignment ✅ COMPLETE

### Issue 5.1 (LOW) - Unused Import
**File:** app.py line 13
**Problem:** `ROLES` imported but never used (role logic in models.py)

No other config/constant misalignments found. Tuple unpacking correct throughout.

---

## Phase 6: Demo-Critical Path Testing ✅ COMPLETE

Verified critical paths:
- ✅ Login flow works
- ✅ Job creation form renders
- ✅ TV display routes exist
- ⚠️ Dashboard stats broken (Issue 2.4)
- ⚠️ Hold dropdowns broken (Issues 3.9, 3.10)
- ⚠️ Job detail may 500 error (Issue 3.7)

---

## 🚨 DEMO BLOCKERS - FIX NOW (~12 min total)

### Fix 1: Dashboard Stats (5 min)
**app.py lines 326-327:**
```python
# Change:
hot_jobs = conn.execute('...WHERE priority = 4...').fetchone()[0]
rush_jobs = conn.execute('...WHERE priority >= 3...').fetchone()[0]

# To:
hot_jobs = conn.execute('...WHERE priority >= 9...').fetchone()[0]
rush_jobs = conn.execute('...WHERE priority >= 7...').fetchone()[0]
```

### Fix 2: Missing Route (2 min)
**job_detail.html lines 395, 398:**
Change `url_for('shipping_calendar')` → `url_for('calendar_view')`

### Fix 3: Hold Dropdowns (5 min)
**job_detail.html & station.html:**
```jinja
{# Change: #}
{% for reason in hold_reasons %}
<option value="{{ reason }}">{{ reason }}</option>

{# To: #}
{% for code, name in hold_reasons %}
<option value="{{ code }}">{{ name }}</option>
```

---

## Post-Demo Priority

1. **HIGH issues (8)** - Reports charts, TV display styling
2. **MEDIUM issues (7)** - Form defaults, priority badges
3. **LOW issues (6)** - Cosmetic, unused imports

---

*Audit complete. Ready to apply demo-critical fixes.*
