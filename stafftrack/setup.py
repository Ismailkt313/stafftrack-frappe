# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe

CUSTOM_ROLES = [
	{"role_name": "Project Manager", "desk_access": 1},
	{"role_name": "Allocation Manager", "desk_access": 1},
	{"role_name": "Staff Worker", "desk_access": 1},
]


def ensure_roles():
	"""Create custom Stafftrack roles if they do not exist."""
	for role in CUSTOM_ROLES:
		if not frappe.db.exists("Role", role["role_name"]):
			doc = frappe.get_doc(
				{
					"doctype": "Role",
					"role_name": role["role_name"],
					"desk_access": role["desk_access"],
				}
			)
			doc.insert(ignore_permissions=True)
