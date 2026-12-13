# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, getdate, today


class ManpowerRequest(Document):
	def validate(self):
		if self.is_new() and self.start_date and getdate(self.start_date) < getdate(today()):
			frappe.throw(_("Start Date cannot be in the past."))
		if self.start_date and self.end_date and getdate(self.start_date) > getdate(self.end_date):
			frappe.throw(_("Start Date cannot be after End Date."))
		if cint(self.headcount_required) < 1:
			frappe.throw(_("Headcount Required must be at least 1."))
		if not self.is_new():
			self.status = compute_request_status(self.name, headcount_required=self.headcount_required)

	def after_insert(self):
		frappe.publish_realtime("stafftrack_board_updated", after_commit=True)

	def on_update(self):
		frappe.publish_realtime("stafftrack_board_updated", after_commit=True)

	def on_trash(self):
		frappe.publish_realtime("stafftrack_board_updated", after_commit=True)


def compute_request_status(request_name, headcount_required=None, exclude_allocation=None):
	"""Return the Manpower Request status ('Open', 'Partially Filled', or 'Fulfilled')."""
	if headcount_required is None:
		headcount_required = frappe.db.get_value("Manpower Request", request_name, "headcount_required")
	headcount = cint(headcount_required) or 1

	filters = {
		"manpower_request": request_name,
		"status": "Assigned",
	}
	if exclude_allocation:
		filters["name"] = ["!=", exclude_allocation]

	assigned_count = frappe.db.count("Staff Allocation", filters=filters)

	if assigned_count <= 0:
		return "Open"
	if assigned_count < headcount:
		return "Partially Filled"
	return "Fulfilled"


def update_manpower_request_status(request_name, exclude_allocation=None):
	"""Recalculate and persist a Manpower Request's status from active allocations."""
	if not request_name or not frappe.db.exists("Manpower Request", request_name):
		return None

	new_status = compute_request_status(request_name, exclude_allocation=exclude_allocation)
	frappe.db.set_value("Manpower Request", request_name, "status", new_status, update_modified=False)
	return new_status
