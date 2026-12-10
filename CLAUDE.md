# Scaffold Management App

This is a Python web application for managing scaffold requests on a construction site. Read TRANSITION.md for the full project context, current state, and handoff instructions before doing anything else.

## Quick start

The database may already exist at `data/scaffold_mgmt.db`. Check first:

```
If data/scaffold_mgmt.db exists → just run: py server.py
If it does not exist → run these in order:
  py dbsync.py
  py seed.py
  py server.py
```

The app runs at **http://localhost:8000**

When the user asks to start or open the app, run `py server.py` for them in a terminal tab and tell them to go to http://localhost:8000.

## Key facts

- Backend: Python stdlib only (no Flask/Django)
- Database: SQLite at data/scaffold_mgmt.db
- Frontend: Single file at static/index.html (vanilla JS, no build step)
- Full build brief: ChatGPT Prompt/Scaffold_Management_Claude_Prompt.md
- Handoff guide: TRANSITION.md
