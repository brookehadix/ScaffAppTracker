# Supplemental Implementation Notes

## Core product principle
Treat the scaffold as a managed, location-based operational asset or work record — not merely a row in a checkout spreadsheet. The authoritative record connects:
- a project and drawing revision,
- a precise selected location,
- a responsible company and contact,
- requested, approved, and actual quantities/dates,
- current lifecycle status,
- supporting documents/photos,
- and an append-only activity history.

## Important distinctions
1. **Requested vs approved vs actual:** Never overwrite requested values with approved values, or approved values with actual field events. Store each separately.
2. **Approval vs installation:** Approval does not mean material was issued or scaffold was erected.
3. **Ready for removal vs removed:** A contractor's notice is not proof of dismantling. GC verification closes the active record.
4. **GC-owned vs subcontractor-owned:** Only GC-managed inventory should affect laydown balances.
5. **Due soon vs overdue:** Compute against the currently approved deadline in the project's timezone. Keep overdue until verified closeout.
6. **Drawing revision:** Historical scaffold locations must remain tied to the drawing revision on which they were selected.

## Location architecture
Recommended configurable tree:
Project -> GA drawing -> major area -> area drawing -> sub-area -> location marker.

Store drawing-relative coordinates normalized to 0..1 (or a consistent viewBox coordinate system), not screen pixels. For polygon hotspots, store normalized vertices and a child-area reference. Keep a location snapshot on each scaffold record so later hierarchy edits do not rewrite history.

## Suggested initial status lifecycle
Draft -> Submitted -> Under Review -> (Needs Information | Denied | Approved)
Approved -> Ready for Pickup (optional inventory allocation) -> Checked Out / Issued -> Installed / In Use -> Ready for Removal -> Removal Verified -> Returned / Inspected (if GC inventory) -> Closed.

Not every record will use every state. For example, subcontractor-owned scaffold may not use GC inventory pickup/return states. Model transitions explicitly and validate them server-side.

## Suggested deadline bands
Make these configurable at project level. Suggested initial defaults:
- 7 days remaining: upcoming
- 3 days remaining: warning
- 1 day remaining: urgent
- Due date: due today
- After due date: overdue

Use the approved removal deadline, not the originally requested date, once approval exists. An extension creates a new deadline version and audit event.

## Inventory integrity
For each inventory item, enforce:
Available = On hand - Reserved - Checked out - Damaged/quarantined (adapt if the chosen ledger model differs).
Prefer an inventory transaction ledger as the source of truth, with balances derived or reconciled from transactions. Use database transactions/locking or equivalent concurrency control when approving allocations.

## Reference application instructions
Reference URL: https://prsdecisionlog.rp.burnsmcd.app/

The GC's intention is to use the same general location-selection experience as the decision-log app. Claude must inspect it if access is available, but must not:
- claim it was inspected if it was not,
- scrape or copy private code/data,
- reuse another product's branding,
- or assume the reference's underlying data model is suitable for scaffolding.

If access is blocked, ask for screenshots or a short screen recording showing the location picker, hierarchy, drawing interaction, and any relevant search behavior.

## Recommended first prototype
Build one end-to-end path before implementing every module:
1. Admin creates one project, uploads a GA drawing and one area drawing.
2. Admin defines one clickable hotspot linking the GA to the area drawing.
3. Subcontractor logs in, selects the area, places a marker, enters quantity and dates, and submits.
4. GC approver reviews and approves with an approved deadline.
5. Coordinator records installation.
6. Active pin appears on the drawing and the register.
7. Deadline status changes as time passes (test with controlled dates).
8. Subcontractor marks ready for removal; GC verifies removal and closes the record.

This prototype validates the most important product risk: the drawing/location workflow and the lifecycle data model.

## Production readiness checklist
- Authentication and server-side authorization tested.
- Company-to-company data isolation tested.
- Project and area access boundaries tested.
- Drawing uploads validated and access-controlled.
- Drawing revisions preserve historical pins.
- Inventory concurrency and negative-stock prevention tested.
- Deadline calculations tested across timezone/daylight-saving boundaries.
- Notifications deduplicated and delivery status recorded.
- Audit history cannot be edited by ordinary users.
- Backups and restore process documented and tested.
- Export permissions tested.
- Error, empty, loading, and offline/poor-connectivity states considered.
- Mobile field use tested on actual devices.

## Open decisions to confirm with the GC
- Scaffold quantity units and whether multiple units are required per request.
- Whether scaffold is GC-owned, subcontractor-owned, or mixed.
- Whether all requests require approval.
- Whether requests can be made for scaffold not sourced from the GC laydown yard.
- Who verifies installation, dismantling, and returns.
- Project timezone and reminder schedule.
- Whether QR codes / unique physical scaffold IDs are required.
- Whether PDF/image drawings are sufficient initially or DWG/CAD support is essential.
- Which email provider / identity provider is available.
- Data retention, hosting, and project security requirements.
