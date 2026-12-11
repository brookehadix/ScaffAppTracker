"""Field definitions. The frontend form, import mapping and CSV export are all driven from this."""

FIELDS = [
    dict(name="request_id", label="Request ID", type="text", group="Request", readonly=True),
    dict(name="request_type", label="Type", type="select", options="request_types", required=True, group="Request"),
    dict(name="status", label="Status", type="select", options="statuses", required=True, group="Request"),
    dict(name="priority", label="Priority", type="select", options="priorities", required=True, group="Request"),
    dict(name="priority_score", label="Priority score", type="number", group="Request"),
    dict(name="needed_by", label="Needed by", type="date", group="Request"),
    dict(name="requested_by_name", label="Requested by", type="text", required=True, group="Requester"),
    dict(name="requested_by_company_or_craft", label="Company / craft", type="text", group="Requester"),
    dict(name="requested_by_email", label="Requester email", type="text", group="Requester"),
    dict(name="reason", label="Reason (why is it needed)", type="textarea", required=True, group="Reason"),
    dict(name="reason_category", label="Reason category", type="select", options="reason_categories", group="Reason"),
    dict(name="site", label="Site", type="text", group="Location"),
    dict(name="area", label="Area", type="text", group="Location"),
    dict(name="unit", label="Unit", type="text", group="Location"),
    dict(name="location_description", label="Location description", type="textarea", group="Location"),
    dict(name="scaffold_tag", label="Scaffold tag", type="text", group="Scaffold"),
    dict(name="linked_request_id", label="Linked scaffold (tag or request ID)", type="text", group="Scaffold",
         help="For Modification / Demolition: the existing scaffold this applies to."),
    dict(name="length_ft", label="Length (ft)", type="number", group="Scaffold"),
    dict(name="width_ft", label="Width (ft)", type="number", group="Scaffold"),
    dict(name="height_ft", label="Height (ft)", type="number", group="Scaffold"),
    dict(name="platform_levels", label="Platform levels", type="number", group="Scaffold"),
    dict(name="load_rating", label="Load rating", type="text", group="Scaffold"),
    dict(name="date_requested", label="Date requested", type="date", group="Dates"),
    dict(name="date_erected", label="Date erected", type="date", group="Dates"),
    dict(name="date_modified", label="Date modified", type="date", group="Dates"),
    dict(name="date_dismantled", label="Date dismantled", type="date", group="Dates"),
    dict(name="assigned_crew", label="Assigned crew", type="text", group="Assignment"),
    dict(name="assigned_contractor", label="Assigned contractor", type="text", group="Assignment"),
    dict(name="notes", label="Notes", type="textarea", group="Notes"),
]
SYSTEM_FIELDS = ["created_at", "created_by", "updated_at", "updated_by", "version"]

MATERIAL_FIELDS = [
    dict(name="item_name", label="Item", type="text", required=True),
    dict(name="item_type", label="Type", type="select", options="item_types"),
    dict(name="size_or_spec", label="Size / spec", type="text"),
    dict(name="quantity_required", label="Required", type="number"),
    dict(name="quantity_issued", label="Issued", type="number"),
    dict(name="quantity_returned", label="Returned", type="number"),
    dict(name="unit", label="Unit", type="text"),
    dict(name="notes", label="Notes", type="text"),
]

DEFAULT_SETTINGS = {
    "request_types": ["New", "Modification", "Demolition"],
    "statuses": ["Requested", "Approved", "Scheduled", "In Progress", "Blocked", "Modified", "Completed", "Cancelled"],
    "priorities": ["1 - Critical", "2 - High", "3 - Medium", "4 - Low"],
    "reason_categories": ["Pipe work", "Insulation", "Painting", "Electrical", "Inspection", "Other"],
    "item_types": ["Tube", "Coupler", "Deck", "Toe board", "Base plate", "Ladder", "Other"],
}
SETTING_LABELS = {
    "request_types": "Request types", "statuses": "Statuses", "priorities": "Priorities (highest first)",
    "reason_categories": "Reason categories", "item_types": "Material item types",
}
CLOSED_STATUSES = ["Completed", "Cancelled"]          # not "open": excluded from overdue / material summary
MARKER_STATES = ["Current", "Planned", "Being Modified", "Being Demolished"]
