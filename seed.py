"""
Seed demo data: companies + scaffold requests across all lifecycle states.
Run once: py seed.py
Skipped automatically on production containers (NO_SEED=1).
"""
import os, sys
os.environ.setdefault("DB_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "scaffold_mgmt.db"))

import db

if os.environ.get("NO_SEED"):
    sys.exit(0)

import datetime
def d(offset):
    return (datetime.date.today() + datetime.timedelta(days=offset)).isoformat()

NOW = db.now_iso()

COMPANIES = [
    "Haki Scaffolding LLC",
    "Turner Erectors Inc.",
    "Atlas Scaffold Co.",
]

REQUESTS = [
    # (sheet_code, zone_code, loc_x, loc_y, company_name, requester_name,
    #  scaffold_type, quantity, unit, purpose, priority,
    #  requested_start, requested_removal, status)
    ("PROCESS","PA-01",0.3,0.4,"Haki Scaffolding LLC","Mike Turner",
     "System Scaffold (Layher / Haki / Plettac)",12,"Bays",
     "Scaffold access for compressor overhaul. All 4 sides of C-101.","Normal",
     d(2),d(30),"submitted"),

    ("PROCESS","PA-02",0.6,0.5,"Turner Erectors Inc.","Sarah Chen",
     "Tube & Clamp",8,"Lifts",
     "Emergency access to reactor shell weld repair zone RX-201.","Urgent",
     d(1),d(14),"under_review"),

    ("UTILITY","UA-01",0.5,0.3,"Atlas Scaffold Co.","James Roy",
     "Mobile Tower",2,"Each",
     "Electrical switchgear panel access — east wall.","Normal",
     d(5),d(20),"approved"),

    ("STORAGE","SA-01",0.4,0.6,"Haki Scaffolding LLC","Mike Turner",
     "Staircase Tower",1,"Each",
     "Elevated access stair tower for laydown yard.","Normal",
     d(-10),d(60),"checked_out"),

    ("PROCESS","PA-03",0.5,0.5,"Turner Erectors Inc.","Sarah Chen",
     "System Scaffold (Layher / Haki / Plettac)",24,"Bays",
     "Full birdcage around pipe rack PR-500 for insulation replacement.","Normal",
     d(-20),d(45),"installed"),

    ("UTILITY","UA-02",0.7,0.4,"Atlas Scaffold Co.","James Roy",
     "Tube & Clamp",6,"Lifts",
     "HVAC duct replacement access. Removal due imminently.","Urgent",
     d(-30),d(5),"ready_removal"),

    ("ADMIN","AA-01",0.5,0.5,"Haki Scaffolding LLC","Mike Turner",
     "Mobile Tower",1,"Each",
     "Admin building fascia repair.","Normal",
     d(-60),d(-10),"closed"),

    ("PROCESS","PA-01",0.7,0.3,"Turner Erectors Inc.","Sarah Chen",
     "Birdcage / Independent",4,"Bays",
     "Emergency: valve failure — immediate scaffold needed at V-110.","Emergency",
     d(0),d(7),"submitted"),

    ("STORAGE","SA-02",0.3,0.7,"Atlas Scaffold Co.","James Roy",
     "Tube & Clamp",3,"Lifts",
     "Equipment storage rack inspection scaffold.","Normal",
     d(3),d(25),"approved"),
]

with db.connect() as conn:
    # Seed companies
    for name in COMPANIES:
        conn.execute("INSERT OR IGNORE INTO companies(name) VALUES(?)", (name,))

    # Seed requests
    for (sheet, zone, lx, ly, co_name, req_name,
         stype, qty, unit, purpose, prio,
         rstart, rrem, status) in REQUESTS:

        cur = conn.execute("""
            INSERT INTO scaffold_requests
              (sheet_code, zone_code, loc_x, loc_y,
               company_name, requester_name,
               scaffold_type, quantity, unit, purpose, priority,
               requested_start, requested_removal, status,
               submitted_at, created_by, created_at, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (sheet, zone, lx, ly, co_name, req_name,
              stype, qty, unit, purpose, prio,
              rstart, rrem, status, NOW, "seed", NOW, NOW))
        rid = cur.lastrowid

        def hist(action, by="seed", detail=None):
            conn.execute("INSERT INTO request_history(request_id,at,by,action,detail) VALUES(?,?,?,?,?)",
                         (rid, NOW, by, action, detail))

        hist("submitted", req_name)

        if status in ("under_review","approved","checked_out","installed","ready_removal","closed"):
            hist("under_review", "GC Coordinator")
        if status in ("approved","checked_out","installed","ready_removal","closed"):
            hist("approved", "GC Approver", "Approved — standard request")
            conn.execute("UPDATE scaffold_requests SET approved_start=?,approved_removal=?,approved_by=?,approved_at=? WHERE id=?",
                         (rstart, rrem, "GC Approver", NOW, rid))
        if status in ("checked_out","installed","ready_removal","closed"):
            hist("checked_out", "GC Coordinator", "Materials checked out")
            conn.execute("UPDATE scaffold_requests SET checkout_by=?,checkout_at=? WHERE id=?",
                         ("GC Coordinator", NOW, rid))
        if status in ("installed","ready_removal","closed"):
            hist("installed", "GC Coordinator", "Scaffold installed and inspected")
            conn.execute("UPDATE scaffold_requests SET installed_by=?,installed_at=? WHERE id=?",
                         ("GC Coordinator", d(-15), rid))
        if status in ("ready_removal","closed"):
            hist("ready_removal", "GC Coordinator", "Work complete — ready for removal")
            conn.execute("UPDATE scaffold_requests SET ready_removal_by=?,ready_removal_at=? WHERE id=?",
                         ("GC Coordinator", NOW, rid))
        if status == "closed":
            hist("removal_verified", "GC Coordinator", "Scaffold removed and area cleared")
            conn.execute("UPDATE scaffold_requests SET removal_verified_by=?,removal_verified_at=?,status='closed' WHERE id=?",
                         ("GC Coordinator", d(-5), rid))

print(f"Seeded {len(REQUESTS)} requests across {len(COMPANIES)} companies.")
