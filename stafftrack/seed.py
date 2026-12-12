# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe


WORKERS = [
	{"worker_name": "Arjun Nair", "role": "Electrician", "phone": "+91 98470 11001", "status": "Active"},
	{"worker_name": "Vishnu Menon", "role": "Electrician", "phone": "+91 98470 11002", "status": "Active"},
	{"worker_name": "Sreejith Kumar", "role": "Electrician", "phone": "+91 98470 11003", "status": "Active"},
	{"worker_name": "Rajesh Pillai", "role": "Plumber", "phone": "+91 98470 11004", "status": "Active"},
	{"worker_name": "Biju Thomas", "role": "Plumber", "phone": "+91 98470 11005", "status": "Active"},
	{"worker_name": "Anand Krishnan", "role": "Technician", "phone": "+91 98470 11006", "status": "Active"},
	{"worker_name": "Deepak Varma", "role": "Technician", "phone": "+91 98470 11007", "status": "Active"},
	{"worker_name": "Manoj Mathew", "role": "Supervisor", "phone": "+91 98470 11008", "status": "Active"},
	{"worker_name": "Suresh Babu", "role": "Supervisor", "phone": "+91 98470 11009", "status": "Active"},
	{"worker_name": "Nikhil Jose", "role": "Developer", "phone": "+91 98470 11010", "status": "Active"},
	{"worker_name": "Meera Das", "role": "Developer", "phone": "+91 98470 11011", "status": "Active"},
	{"worker_name": "Kiran Raj", "role": "Helper", "phone": "+91 98470 11012", "status": "Active"},
]

LEAVES = [
	{
		"worker_name": "Sreejith Kumar",
		"from_date": "2026-12-14",
		"to_date": "2026-12-16",
		"reason": "Family function",
		"status": "Approved",
	},
	{
		"worker_name": "Biju Thomas",
		"from_date": "2026-12-15",
		"to_date": "2026-12-17",
		"reason": "Medical appointment",
		"status": "Approved",
	},
	{
		"worker_name": "Suresh Babu",
		"from_date": "2026-12-18",
		"to_date": "2026-12-20",
		"reason": "Personal leave",
		"status": "Approved",
	},
]

REQUESTS = [
	{
		"project_name": "Kochi Metro Site",
		"role_required": "Electrician",
		"headcount_required": 2,
		"start_date": "2026-12-14",
		"end_date": "2026-12-18",
		"status": "Open",
	},
	{
		"project_name": "Infopark Phase III",
		"role_required": "Plumber",
		"headcount_required": 2,
		"start_date": "2026-12-15",
		"end_date": "2026-12-20",
		"status": "Open",
	},
	{
		"project_name": "Technopark Server Upgrade",
		"role_required": "Technician",
		"headcount_required": 1,
		"start_date": "2026-12-13",
		"end_date": "2026-12-17",
		"status": "Open",
	},
	{
		"project_name": "Smart City Control Room",
		"role_required": "Supervisor",
		"headcount_required": 1,
		"start_date": "2026-12-16",
		"end_date": "2026-12-22",
		"status": "Open",
	},
]


def run():
	"""Insert realistic sample workers, approved leaves, and manpower requests."""
	worker_ids = {}
	created_workers = 0
	for row in WORKERS:
		existing = frappe.db.get_value("Staff Worker", {"worker_name": row["worker_name"]}, "name")
		if existing:
			worker_ids[row["worker_name"]] = existing
			continue
		doc = frappe.get_doc({"doctype": "Staff Worker", **row})
		doc.insert(ignore_permissions=True)
		worker_ids[row["worker_name"]] = doc.name
		created_workers += 1

	created_leaves = 0
	for leave in LEAVES:
		worker_id = worker_ids[leave["worker_name"]]
		exists = frappe.db.exists(
			"Staff Leave",
			{
				"worker": worker_id,
				"from_date": leave["from_date"],
				"to_date": leave["to_date"],
			},
		)
		if exists:
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Staff Leave",
				"worker": worker_id,
				"from_date": leave["from_date"],
				"to_date": leave["to_date"],
				"reason": leave["reason"],
				"status": leave["status"],
			}
		)
		doc.insert(ignore_permissions=True)
		created_leaves += 1

	created_requests = 0
	for req in REQUESTS:
		exists = frappe.db.exists(
			"Manpower Request",
			{"project_name": req["project_name"], "start_date": req["start_date"]},
		)
		if exists:
			continue
		doc = frappe.get_doc({"doctype": "Manpower Request", **req})
		doc.insert(ignore_permissions=True)
		created_requests += 1

	frappe.db.commit()
	return {
		"workers_created": created_workers,
		"leaves_created": created_leaves,
		"requests_created": created_requests,
	}
