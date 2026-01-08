# LaX Scheduler - Development Session Starter

## Context
I have a demo for my CEO at **11:00 AM CST on January 8, 2026**. 

The `PLAN.md` file describes what the app should do - this is the authoritative specification we created after extensive requirements gathering.

The `CLAUDE.md` file is a quick reference guide.

The code files (`app.py`, `models.py`, `config.py`) show what currently exists.

## What I Need

**Phase 1: Gap Analysis**
Review the existing code against PLAN.md and give me a prioritized list of:
1. What's broken or buggy (critical)
2. What's missing that I need for the demo
3. What's missing but can wait until after January 8

**Phase 2: Demo-Critical Fixes**
For the demo, I need these working:
- Job creation workflow (Estimator creates bid → marks won → Foreman assigns workcenters)
- Hold/release functionality
- TV display - management view (all jobs, sortable, clickable)
- TV display - workcenter columns (1-7 workcenters per display, auto-refresh)
- 5 pre-loaded demo jobs at various stages (see PLAN.md Section 16)
- Basic notes attached to jobs

**Phase 3: Implementation**
Fix issues one at a time. Show me what you're changing and why. Wait for my approval before moving to the next fix.

## Constraints
- Working is more important than perfect
- Don't restructure the database unless absolutely necessary for demo functionality
- I need to be able to test after each change
- Time is extremely limited - prioritize ruthlessly

## Demo Flow I Need to Show
1. Create a new job as Estimator
2. Mark bid as won
3. Foreman assigns workcenters to the job
4. Show the job appearing on TV displays
5. Put a job on hold, show it updating on displays
6. Walk through the 5 pre-loaded jobs at different stages
7. Show management dashboard with all jobs visible

Let's start with Phase 1 - the gap analysis.
