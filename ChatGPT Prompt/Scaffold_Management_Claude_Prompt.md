# Claude Build Brief: Scaffold Management & Tracking Application

## Your role
Act as a senior product designer, solution architect, and full-stack engineer. Design and build a production-minded, secure, mobile-friendly web application for a general contractor (GC) managing scaffolding across a large construction site with multiple subcontractors, buildings, areas, and work fronts.

Do not build a generic CRUD demo. The core of the product is a location-based scaffold register tied to the project's drawing hierarchy, with controlled requests, approvals, inventory tracking, deadlines, and a reliable audit trail.

## Reference application and location experience
Reference decision-log application: https://prsdecisionlog.rp.burnsmcd.app/

The GC will provide this reference to you. Reuse the same general location-selection experience, conventions, and interaction patterns for selecting a project location wherever technically and legally appropriate. In particular:
- Inspect the reference application's location workflow and visual behavior if you can access it.
- Reuse its location hierarchy / location picker approach rather than inventing a completely different one.
- Do not copy its decision-log business logic, private source code, branding, or data. This is a reference for the location experience only.
- If the site is inaccessible, login-protected, or cannot be inspected, do not pretend you inspected it. Ask the GC for screenshots or a short screen recording and implement a configurable location picker in the meantime.
- The GC will provide a General Arrangement (GA) drawing and area drawings. The intended navigation is: overall GA -> highlighted major area -> enlarged area drawing -> more specific sub-area / scaffold location.
- Make drawing and location data configurable by project administrators. Do not hard-code project-specific area names.

## Product goals
1. Let subcontractors request scaffold by selecting the physical site location on drawings, entering required details, and specifying the requested duration.
2. Let authorized GC personnel review, approve, deny, modify, and track requests.
3. Show all active scaffold locations as clickable pins on drawings.
4. Show who is responsible for each scaffold, what was approved, when it was installed/checked out, and when it must be removed.
5. Manage GC-controlled scaffold inventory in a laydown yard, including available, reserved, checked-out, damaged, and returned quantities.
6. Highlight approaching and overdue removal deadlines and notify responsible people.
7. Maintain a complete, tamper-evident activity history for requests, approvals, extensions, installation, inspections, dismantling, and returns.
8. Work well on desktop for GC coordinators and on mobile for field subcontractors.

## User roles and permissions
Implement role-based access control. Suggested roles:
- **GC Administrator:** manage projects, drawings, areas, companies, users, roles, settings, inventory, and all records.
- **GC Scaffold Coordinator / Approver:** review requests, approve/deny, adjust approved quantities and dates, manage active checkouts, extensions, removals, and inventory.
- **Area Manager:** view and manage records in assigned areas; optionally approve within delegated authority.
- **Subcontractor Company Admin:** manage users for their company and view that company's requests and scaffold records.
- **Subcontractor Requester:** create requests, view own company's requests, request extensions, report ready-for-removal, and upload supporting photos.
- **Inspector / Safety:** view relevant records and record inspection outcomes/deficiencies, without changing commercial checkout data unless explicitly authorized.
- **Read-only / Project Leadership:** view maps, dashboards, and reports.

Enforce permissions on the server/API and database queries, not merely by hiding UI controls. A subcontractor must never see or edit another subcontractor's private records. GC users should only access projects/areas permitted by their role.

## Core application navigation
Create a clean application shell with:
1. Dashboard
2. Site Map
3. Requests & Approvals
4. Active Scaffold
5. Laydown Inventory
6. Returns & Removals
7. Contractors
8. Reports & Exports
9. Administration / Settings

Use a consistent visual language, clear status colors, responsive layouts, accessible controls, search, sorting, filtering, and helpful empty states.

## 1. Dashboard
Provide a high-level operational overview:
- Active scaffold count / quantity
- Pending requests
- Approved but not yet checked out
- Due soon
- Overdue
- Awaiting removal verification
- Laydown inventory available / reserved / checked out / damaged
- Activity feed of recent events
- Filters by project, area, contractor, status, and date range
- Clickable metrics that open the relevant filtered records

Do not use fabricated production data. Seed clearly labeled demo data only in development.

## 2. Drawing-based site map and location selection
This is a defining feature.

### Drawing hierarchy
Support a configurable hierarchy, for example:
Project -> GA drawing -> Major Area -> Area drawing -> Sub-area -> precise point / scaffold location.

Allow administrators to:
- Create and edit projects and area hierarchy
- Upload and version drawings (PDF and image formats at minimum; assess CAD/DWG support separately)
- Set drawing title, revision, effective date, parent area, and scale/metadata
- Define clickable polygons or hotspots over major areas on the GA drawing
- Link each hotspot to its child drawing / area
- Configure deeper levels where needed
- Retire obsolete drawings while preserving historical records and their drawing revision reference

### Map interactions
- Pan and zoom without losing pin accuracy.
- Click a highlighted region to drill down; provide breadcrumbs and a clear Back action.
- Click a scaffold pin to open a detail panel with scaffold/request ID, contractor, responsible contact, location path, quantity/measurement, purpose, status, installation/check-out date, approved removal deadline, and activity history.
- Place a new request marker at the selected point or within a selected sub-area.
- Keep marker coordinates normalized to the drawing image/viewBox so they remain correctly positioned at different zoom levels and screen sizes.
- Support marker clustering or aggregation where many scaffolds are close together.
- Include filters for contractor, area, status, due-date range, scaffold type, and inventory/source.
- Include a legend and accessible non-color status labels.
- Provide list/table alternative to map for accessibility and field use.
- Never infer exact physical coordinates from a drawing. The user must select the location or the administrator must configure it.

### Drawing integrity
Preserve the drawing revision used when a request was created. If a drawing is replaced or revised, existing records must still show the original referenced drawing/revision and their selected location. Provide a deliberate migration/reposition workflow rather than silently moving historical pins.

## 3. Subcontractor request workflow
Create a simple, guided, mobile-friendly request form. Capture:
- Project
- Requesting company (derived from authenticated user where possible)
- Requester name and contact details
- Selected drawing location / location hierarchy / map point
- Scaffold type or configuration (configurable list)
- Quantity and unit(s): support configurable units such as bays, lifts, square feet, linear feet, sets, or other project-defined measures. Do not assume one unit is sufficient.
- Intended work / purpose
- Requested start date
- Requested removal date / duration
- Priority / urgency with reason
- Access constraints or special requirements
- Supporting notes
- Photo / document attachments
- Optional work package, work order, or subcontract reference

Validate dates, required fields, quantity > 0, and permitted project/area access. Show a review screen before submission. Generate a unique request ID. Send an in-app notification to the appropriate GC approval queue.

Subcontractors can:
- View their company's requests and status
- See GC comments / requests for clarification
- Edit a pending request if permitted
- Cancel a pending request
- Submit an extension request without overwriting the original approved deadline
- Mark scaffold as ready for removal
- Upload installation / condition / removal photos
- See a clear history of status changes

## 4. GC review and approval workflow
Provide an approval queue with search, filters, and request details. Authorized GC users can:
- Approve, deny, or return for more information
- Add internal notes and contractor-visible comments separately
- Adjust approved quantity, units, dates, location, and conditions with a recorded reason
- Assign a coordinator / area owner
- Approve partially if only some requested quantity is available
- Flag location conflicts or overlapping requests
- Require additional documentation
- Set an approved removal deadline and any reminder schedule
- Record approver, timestamp, and decision rationale

**Important lifecycle distinction:** Approval is not the same as physical checkout or installation. An approved request must not automatically decrement inventory or appear as physically installed. Provide separate events/actions for:
- Approved
- Ready for pickup / allocation (if inventory applies)
- Checked out / issued
- Installed / in use
- Ready for removal
- Dismantled / removed
- Returned and inspected (for GC-owned inventory)

Keep requested dates and approved dates separately. Preserve the original values and all subsequent changes.

## 5. Laydown yard inventory
Build a dedicated inventory area for GC-owned or GC-managed scaffold materials.

Track inventory by configurable item/type and unit, with:
- Item / scaffold type / description
- Quantity on hand
- Available quantity
- Reserved quantity
- Checked-out quantity
- Damaged / quarantined quantity
- Storage / laydown location
- Condition
- Optional asset or bundle ID / QR code
- Last count date and responsible person

Support:
- Inventory adjustments with reason and audit log
- Reservation requests and approval
- Partial allocation
- Issue / checkout confirmation
- Return confirmation and condition inspection
- Damaged / missing / quarantined handling
- Reconciliation / cycle counts
- Prevention of over-reservation and negative available balances
- A clear distinction between GC-owned inventory and subcontractor-owned scaffolding

For subcontractor-owned scaffold, record usage/location and dates without incorrectly counting it as GC laydown inventory.

Use transactional server-side checks to prevent two simultaneous approvals from allocating the same stock.

## 6. Active scaffold register and deadline management
Create a searchable register and map view of all active scaffold. Each record should include:
- Unique scaffold record ID
- Related request ID
- Contractor and responsible person
- Project / area / precise location
- Scaffold type and quantity by unit
- Owner/source (GC inventory or subcontractor)
- Actual installed / checkout date
- Approved removal deadline
- Current status
- Assigned GC coordinator
- Inspection status, where applicable
- Latest update and full history

Deadline logic:
- Configurable warning windows (e.g. 7 days, 3 days, 1 day, due today, overdue); administrators can change these.
- Clearly distinguish "due soon" from "overdue".
- Do not calculate urgency from requested dates when an approved deadline exists.
- Extensions must require approval and create a new deadline version while retaining prior deadlines.
- Keep a record overdue until authorized removal verification closes it; do not auto-close at midnight.
- Allow filtering, sorting, bulk export, and drill-through to map pin.

## 7. Returns, removals, and closeout
Support:
- Contractor marks ready for removal
- GC schedules / acknowledges removal
- Record actual dismantled/removed date and responsible person
- For GC inventory, record returned quantity, condition, missing/damaged items, and inspection outcome
- Close the active scaffold record only after the required closeout steps are complete
- Preserve photos, comments, timestamps, and audit events

## 8. Notifications
Provide in-app notifications as a baseline. Make email notifications configurable and implement them only with a supported email provider and credentials supplied by the GC.

Notify relevant parties for:
- New request submitted
- Request approved / denied / needs more information
- Request nearing approved removal deadline
- Deadline reached / overdue
- Extension requested / approved / denied
- Ready-for-removal submission
- Removal / return verified
- Inventory low or allocation conflict

Avoid notification spam: configurable thresholds, deduplication, recipient preferences, and notification history. Do not claim email/SMS delivery unless an actual provider is configured and confirms it. Do not send SMS unless explicitly approved and configured.

## 9. Reports and exports
Provide filterable reports:
- Active scaffold by project / area / contractor
- Due soon and overdue
- Request and approval turnaround
- Contractor usage / duration
- Laydown inventory balances and movements
- Returns, damaged, missing, and quarantined items
- Historical activity / audit report
- Area occupancy / scaffold density

Allow CSV and Excel export. Include report generation time, filters, and timezone. Respect permissions in exported data.

## 10. Audit, security, and reliability
- Maintain append-only audit events for material actions and changes.
- Record actor, action, entity, timestamp, previous/new values where appropriate, and reason.
- Do not allow normal users to erase audit history.
- Use secure authentication and role-based authorization.
- Validate all input server-side.
- Protect file uploads (type/size limits, authorization, safe storage).
- Use environment variables for secrets; never commit credentials.
- Include backups / restore guidance and database migrations.
- Use a consistent project timezone for date deadlines and display.
- Handle concurrency for approvals and inventory.
- Provide error handling, loading states, and meaningful validation.
- Do not expose private project information to unauthenticated users.
- Include basic accessibility and keyboard navigation.

## 11. Suggested data model
Design a relational schema (or equivalent with strong relational constraints) for at least:
- Projects
- ProjectMemberships / UserProjectAccess
- Users
- Companies / Contractors
- CompanyUsers
- Roles / Permissions
- Drawings
- DrawingRevisions
- Areas / LocationNodes
- DrawingHotspots
- ScaffoldRequests
- RequestAttachments
- RequestComments
- ApprovalDecisions
- ScaffoldRecords / ActiveScaffolds
- ScaffoldRecordLocationSnapshots
- ScaffoldTypes
- QuantityUnits
- InventoryItems
- InventoryLocations
- InventoryTransactions
- InventoryReservations / Allocations
- ExtensionRequests
- RemovalEvents
- InspectionRecords
- Notifications
- AuditEvents

Use stable IDs, foreign keys, indexes for common filters, created/updated timestamps, and soft-retirement where historical references must remain valid. Model requested vs approved vs actual dates separately. Avoid storing a single free-text location as the only location representation.

## 12. Technical approach and delivery expectations
First inspect the existing repository and identify its stack before changing files. If there is no existing project, propose a sensible, maintainable stack and explain why. Prefer a conventional web architecture with:
- Responsive frontend
- Authenticated backend/API
- Relational database
- Secure drawing/file storage
- Background job mechanism for deadline notifications
- Automated tests

Do not choose a technology solely because it is fashionable. If the environment already provides a preferred stack, use it unless there is a compelling reason not to.

### Build in vertical slices
Phase 1 — Foundation:
- App shell, authentication, roles, companies, project/area hierarchy
- Drawing upload/viewer and location navigation
- Basic request submission and request register

Phase 2 — Operational workflow:
- Approval queue and decisions
- Active scaffold records and map pins
- Deadline calculations and in-app notifications
- Extension requests and removal closeout

Phase 3 — Inventory:
- Laydown inventory, reservations, allocation, checkout, returns, condition tracking

Phase 4 — Reporting and hardening:
- Reports, exports, audit views, accessibility, security tests, performance, backups

Deliver a working end-to-end vertical slice before polishing every screen. Use realistic demo data only in a development/demo environment and clearly label it.

## 13. Required deliverables
Before or during implementation, provide:
1. A concise architecture and stack recommendation.
2. A screen / route map.
3. A database schema and explanation of key relationships.
4. A role-permission matrix.
5. A workflow/state-transition diagram or clear written equivalent.
6. A list of assumptions and unresolved questions.
7. A phased implementation plan.
8. Working application code, not just mockups.
9. Database migrations / seed data for development.
10. Automated tests for key workflows, authorization, deadline logic, and inventory concurrency.
11. Setup instructions in README, including environment variables.
12. A clear list of features that are implemented, mocked, or still require external credentials/services.

## 14. Acceptance criteria
The app is not complete until these scenarios work end-to-end:

### Scenario A — Subcontractor request
A logged-in subcontractor selects their project, drills down through the GA and area drawings, places/selects a location, enters quantity/unit, purpose, requested start and removal dates, attaches a photo, reviews, and submits. A unique request appears in the GC queue.

### Scenario B — GC approval
An authorized GC approver reviews the request, sees the location on the drawing and any conflicts, approves all or part of it, sets approved dates/quantity/conditions, and records a decision. The requester sees the decision. The record is not falsely marked installed or checked out.

### Scenario C — Active scaffold and deadline
A coordinator records actual installation/checkout. A pin appears on the relevant drawing. Clicking it shows contractor, quantity, location, installed date, approved removal deadline, status, and history. Due-soon and overdue logic works using the project timezone.

### Scenario D — Extension
A subcontractor requests an extension. The original deadline remains visible in history. GC approves or denies. Only an approved extension changes the current deadline.

### Scenario E — Laydown inventory
A subcontractor requests available GC inventory. The system prevents over-allocation under concurrent requests. GC approves a quantity, records issue, and later records return, condition, and discrepancies. Balances reconcile.

### Scenario F — Removal and closeout
A subcontractor marks scaffold ready for removal. GC verifies dismantling/removal. If GC inventory was used, returned quantities and condition are recorded. The active record closes only after required steps.

### Scenario G — Access control
A subcontractor from Company A cannot see Company B's requests, scaffold records, attachments, or reports, including through direct API requests or manipulated IDs. GC roles can only access authorized projects/areas.

### Scenario H — Drawing revision
A new drawing revision is uploaded. Existing records retain their original drawing revision and location snapshot. New requests use the current revision unless an administrator chooses otherwise.

## 15. Working method and communication
- Start by inspecting the repository, deployment environment, and reference location application.
- Tell me what you can and cannot access.
- Do not invent observations about the reference app.
- Ask focused questions only when an answer blocks a consequential design decision. Otherwise document a reasonable assumption and proceed.
- Keep a running implementation checklist and update README / project notes.
- Make small, testable changes. Run tests and report failures honestly.
- Do not silently replace or discard existing project files.
- Do not claim a feature is complete if it is only a visual placeholder.
- Prioritize data integrity, permission boundaries, and reliable location tracking over decorative UI.

## Initial instruction
Begin by inspecting the provided codebase and the reference decision-log application's location workflow. Then return:
1. what you inspected,
2. what you could not access,
3. your proposed stack and architecture,
4. the first implementation slice you will build,
5. any blocking questions.

After that, proceed with implementation in the agreed environment.
