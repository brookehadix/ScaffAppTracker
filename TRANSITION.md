# Scaffold Management App — AI & User Transition Guide

## Instructions for Claude Code

When this folder is opened in Claude Code and the user says "read transition md", read this file completely before doing anything else. Then confirm to the user what you understand about the project, the current state of the app, and what still needs to be done. Ask what they want to work on first.

Do not assume the app is deployed anywhere. The **local folder is the only up-to-date version**. There is no live server yet. All development happens on localhost.

---

## What this project is

A Python web application for a general contractor (GC) managing scaffolding across a large industrial construction site. Subcontractors use it to request scaffold by selecting a location on a site drawing. GC personnel review, approve, and track those requests through a full lifecycle — from submission through installation, deadline tracking, removal, and closeout.

The original detailed build brief is in:
`ChatGPT Prompt/Scaffold_Management_Claude_Prompt.md`

Implementation notes and design decisions are in:
`ChatGPT Prompt/IMPLEMENTATION_NOTES.md`

**Read both before making any architectural changes.**

---

## Tech stack

- **Backend:** Python 3, standard library only (`http.server`, `sqlite3`, `json`, `pathlib`) — no Flask, no Django, no external web framework
- **Database:** SQLite, stored at `data/scaffold_mgmt.db`
- **Frontend:** Single-page app in `static/index.html` — vanilla JavaScript, no React, no build step
- **File storage:** Local uploads in `data/uploads/`
- **Deployment target:** Docker container → Burns & McDonnell Rapid Prototype platform → https://scaffoldmanager.rp.burnsmcd.app

---

## Current state of the app (as of handoff)

### What is built and working on localhost:
- Drawing-based site map with SVG pin placement for location selection
- Scaffold request submission form (company, location, type, quantity, dates, priority, purpose)
- Request status lifecycle: `submitted → under_review → approved → checked_out → installed → ready_removal → closed`
- GC approval/review queue with status updates
- Active scaffold register (list view)
- Deadline tracking with due-soon / overdue logic
- Request history/audit trail per request
- Demo data seeder: 9 requests across 3 companies spanning all lifecycle states
- Configurable scaffold types, units, and deadline warning bands (via `config.json`)

### What is NOT yet built (future phases):
- Full approval workflow with comments, partial approvals, coordinator assignment
- Map pins on active scaffold (pins exist on request map but not on the active register map)
- Extension requests (subcontractor requests more time)
- Removal closeout (GC verifies dismantling)
- Laydown yard inventory module (GC-owned scaffold materials)
- In-app notifications
- Email notifications
- Reports and CSV/Excel exports
- Role-based access control / multi-user authentication (currently single-user)
- Photo/document attachments
- Drawing upload and versioning (current drawings are static SVG in areas.json)

---

## How to run it locally

Do this first. Localhost is the latest version of the app.

**Step 1 — Install dependencies:**
```bash
pip install -r requirements.txt
```

**Step 2 — Create the database schema:**
```bash
python dbsync.py
```

**Step 3 — Load demo data (run once):**
```bash
python seed.py
```

**Step 4 — Start the server:**
```bash
python server.py
```

**Step 5 — Open the app:**
Go to http://localhost:8000

---

## Project files explained

| File | What it does |
|------|-------------|
| `server.py` | Web server — HTTP routing, API endpoints, request handling |
| `db.py` | Database helpers — connection, queries, audit logging |
| `dbsync.py` | Schema creation and migrations — always run first on a new machine |
| `seed.py` | Populates demo data — 9 scaffold requests across all lifecycle states |
| `storage.py` | File upload save/retrieve logic |
| `config.json` | Project config — scaffold types, quantity units, priority levels, deadline warning windows, timezone |
| `static/index.html` | Entire frontend — single HTML file with embedded JS and CSS |
| `static/plan/areas.json` | Site drawing area definitions — zones, coordinates, drawing hierarchy |
| `requirements.txt` | Python pip dependencies |
| `Dockerfile` | Container build for deployment to the Rapid Prototype platform |
| `.github/workflows/build_and_push.yaml` | CI/CD — builds Docker image and pushes to JFrog on a version tag |
| `ChatGPT Prompt/Scaffold_Management_Claude_Prompt.md` | Full original build brief — read this |
| `ChatGPT Prompt/IMPLEMENTATION_NOTES.md` | Architecture decisions, lifecycle model, open questions |

---

## Git status

The local folder is a git repository with **one commit** containing all 15 project files. There is no remote set up yet — that is what the GitHub steps below are for. The local commit is the source of truth.

---

## Getting GitHub access and a repository (do this while developing locally)

You need two IT requests. Both go through the same self-service portal:

> **Burns & McDonnell IT Self-Service Portal:**
> https://burnsmcd.sharepoint.com/sites/maccentral-IT/SitePages/Self-Service.aspx?isSPOFile=1&xsdata=MDV8MDJ8fDgxMTgxNjg0MjAyOTRkZTVjM2M5MDhkZjI5ZmRiMGZjfGJmYmI5YTJiNmQ5OTRlNzhiM2M3OTUwMDVkNTU1YzhifDB8MHw2MzkyNzU4NDE2ODI3MjI3NTB8VW5rbm93bnxWR1ZoYlhOVFpXTjFjbWwwZVZObGNuWnBZMlY4ZXlKRFFTSTZJbFJsWVcxelgwRlVVRk5sY25acFkyVmZVMUJQVEU5R0lpd2lWaUk2SWpBdU1DNHdNREF3SWl3aVVDSTZJbGRwYmpNeUlpd2lRVTRpT2lKUGRHaGxjaUlzSWxkVUlqb3hNWDA9fDF8TDJOb1lYUnpMekU1T2pSaU5HVTNZbUprTFRRek9ETXRORGhrWmkwNE5XUXdMV1JsWVRVM01UQXlNR05sTmw5aU56TTBZV1ZoWkMwMU9EWTNMVFExTWpBdFlqTTRPQzAwTnpVNVpEbG1aRGRrT0dKQWRXNXhMbWRpYkM1emNHRmpaWE12YldWemMyRm5aWE12TVRjNU1UazROek0yTmpJNU9BPT18OGQ2MWU2ZjA3YjYxNGM3ZDM2NGMwOGRmMjlmZGIwZmN8MDI2MWE5NTMwMWFlNGZhMmFhZDY3NDFkZjM3ZjQ3MDI%3D&sdata=Y200Z1QzTjdaSk4zZ29ucWNNbGI3L0xmM3VrdDA1bTF2VUw0SlRZdTUzTT0%3D&ovuser=bfbb9a2b-6d99-4e78-b3c7-95005d555c8b%2Clehuntrods%40burnsmcd.com&TeamsCID=19372cff-f68e-4fd8-9675-9c9aa1146a87&OR=Teams-HL&CT=1792073557211&clickparams=eyJBcHBOYW1lIjoiVGVhbXMtRGVza3RvcCIsIkFwcFZlcnNpb24iOiI0OS8yNjA5MTcxMjIyNiJ9&linkOpenTime=1792073557212

**Request 1 — GitHub ID**
If you do not already have a Burns & McDonnell GitHub account, request one through the portal above. You will need this before you can request the app.

**Request 2 — Rapid Prototyping App**
Request a new Rapid Prototype application through the same portal. This provisions:
- A new private GitHub repository under the `burnsmcd` org
- A live deployment URL (e.g. `https://[your-app-name].rp.burnsmcd.app`)
- A CI/CD pipeline that auto-deploys on a version tag push

The app auto-deploys within ~15 minutes of the IT ticket completing.

---

## Pushing to GitHub once IT access is ready

When IT provisions the new repository, run these commands to point the local repo at it and push:

```bash
git remote set-url origin git@github.com:burnsmcd/YOUR-NEW-REPO-NAME.git
git push -u origin main
```

Replace `YOUR-NEW-REPO-NAME` with whatever IT names the repo.

If the new repo already has files (a template README etc.), merge first:
```bash
git fetch origin
git merge origin/main --allow-unrelated-histories
git push -u origin main
```

---

## Work to do next (suggested order)

1. Run locally and confirm the app works end-to-end (see How to run above)
2. Submit IT requests for GitHub ID and Rapid Prototype while developing
3. Continue building Phase 2 features (approval workflow, map pins on active scaffold, extensions, removal closeout)
4. Push to GitHub once IT access arrives — the platform deploys automatically
5. Then Phase 3 (inventory) and Phase 4 (reports, security, hardening)

The full feature list and acceptance criteria are in the build brief:
`ChatGPT Prompt/Scaffold_Management_Claude_Prompt.md`
