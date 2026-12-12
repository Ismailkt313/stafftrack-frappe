# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe.utils.password import update_password
from stafftrack.setup import ensure_roles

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
	{
		"worker_name": "Arjun Nair",
		"from_date": "2026-12-15",
		"to_date": "2026-12-16",
		"reason": "Outstation travel",
		"status": "Pending",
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
		"project_name": "Lulu Mall HVAC Maintenance",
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

DEMO_USERS = [
	{
		"email": "pm@stafftrack.com",
		"first_name": "Project",
		"last_name": "Manager",
		"role": "Project Manager",
		"password": "Demo@123",
	},
	{
		"email": "ops@stafftrack.com",
		"first_name": "Operations",
		"last_name": "Manager",
		"role": "Allocation Manager",
		"password": "Demo@123",
	},
]


def create_demo_users():
	"""Create Project Manager and Allocation Manager test users if they do not exist."""
	ensure_roles()
	created = []
	for spec in DEMO_USERS:
		if frappe.db.exists("User", spec["email"]):
			user = frappe.get_doc("User", spec["email"])
			existing_roles = {r.role for r in user.roles}
			if spec["role"] not in existing_roles:
				user.append("roles", {"role": spec["role"]})
				user.save(ignore_permissions=True)
			continue

		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": spec["email"],
				"first_name": spec["first_name"],
				"last_name": spec["last_name"],
				"enabled": 1,
				"user_type": "System User",
				"send_welcome_email": 0,
				"roles": [{"role": spec["role"]}],
			}
		)
		user.insert(ignore_permissions=True)
		update_password(user.name, spec["password"])
		created.append(spec["email"])

	frappe.db.commit()
	return created


def rename_legacy_dummy_requests():
	"""Rename any 'house cleaning' dummy request to 'Lulu Mall HVAC Maintenance'."""
	legacy = frappe.get_all(
		"Manpower Request",
		filters={"project_name": "house cleaning"},
		pluck="name",
	)
	for name in legacy:
		frappe.db.set_value("Manpower Request", name, "project_name", "Lulu Mall HVAC Maintenance")
	return legacy


def run():
	"""Insert roles, demo users, sample workers, leaves, and manpower requests."""
	ensure_roles()
	created_users = create_demo_users()
	renamed = rename_legacy_dummy_requests()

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
		"users_created": created_users,
		"renamed_requests": renamed,
		"workers_created": created_workers,
		"leaves_created": created_leaves,
		"requests_created": created_requests,
	}
