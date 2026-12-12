# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from stafftrack.stafftrack.doctype.staff_allocation.staff_allocation import (
	find_overlapping_allocation,
	find_overlapping_leave,
)


def _resolve_worker(worker_identifier):
	"""Return the Staff Worker document name from either its ID or worker_name."""
	if not worker_identifier:
		frappe.throw(_("Worker is required."))

	if frappe.db.exists("Staff Worker", worker_identifier):
		return worker_identifier

	matched = frappe.db.get_value("Staff Worker", {"worker_name": worker_identifier}, "name")
	if matched:
		return matched

	frappe.throw(_("Staff Worker {0} not found.").format(worker_identifier), frappe.DoesNotExistError)


@frappe.whitelist()
def get_board_data():
	"""Return all Manpower Request records with assigned_count and assigned_workers."""
	requests = frappe.get_all(
		"Manpower Request",
		fields=[
			"name",
			"project_name",
			"role_required",
			"headcount_required",
			"start_date",
			"end_date",
			"status",
		],
		order_by="start_date asc, creation asc",
	)

	allocations = frappe.db.sql(
		"""
		SELECT
			sa.name AS allocation_name,
			sa.manpower_request,
			sa.worker,
			sa.start_date,
			sa.end_date,
			sa.status,
			sw.worker_name,
			sw.role,
			sw.phone
		FROM `tabStaff Allocation` sa
		LEFT JOIN `tabStaff Worker` sw ON sw.name = sa.worker
		WHERE sa.status = 'Assigned'
		ORDER BY sa.creation asc
		""",
		as_dict=True,
	)

	by_request = {}
	for alloc in allocations:
		by_request.setdefault(alloc.manpower_request, []).append(alloc)

	for req in requests:
		assigned = by_request.get(req.name, [])
		req["assigned_count"] = len(assigned)
		req["assigned_workers"] = assigned

	return requests


@frappe.whitelist()
def get_worker_availability(request_name):
	"""Return active workers matching role_required split into available and unavailable."""
	req = frappe.get_doc("Manpower Request", request_name)
	workers = frappe.get_all(
		"Staff Worker",
		filters={"status": "Active", "role": req.role_required},
		fields=["name", "worker_name", "role", "phone", "status"],
		order_by="worker_name asc",
	)

	available = []
	unavailable = []

	for worker in workers:
		leave = find_overlapping_leave(worker.name, req.start_date, req.end_date)
		if leave:
			worker["reason"] = _("On Leave ({0} to {1})").format(leave.from_date, leave.to_date)
			unavailable.append(worker)
			continue

		allocation = find_overlapping_allocation(worker.name, req.start_date, req.end_date)
		if allocation:
			project = allocation.project_name or allocation.manpower_request
			worker["reason"] = _("Assigned to {0}").format(project)
			unavailable.append(worker)
			continue

		available.append(worker)

	return {
		"request": {
			"name": req.name,
			"project_name": req.project_name,
			"role_required": req.role_required,
			"headcount_required": req.headcount_required,
			"start_date": req.start_date,
			"end_date": req.end_date,
			"status": req.status,
		},
		"available": available,
		"unavailable": unavailable,
	}


@frappe.whitelist()
def assign_worker(request_name, worker_name):
	"""Create a Staff Allocation for a request/worker and return updated request status."""
	req = frappe.get_doc("Manpower Request", request_name)
	worker_id = _resolve_worker(worker_name)

	allocation = frappe.get_doc(
		{
			"doctype": "Staff Allocation",
			"manpower_request": req.name,
			"worker": worker_id,
			"start_date": req.start_date,
			"end_date": req.end_date,
			"status": "Assigned",
		}
	)
	allocation.insert()

	updated_status = frappe.db.get_value("Manpower Request", req.name, "status")
	return {
		"allocation": allocation.name,
		"manpower_request": req.name,
		"worker": worker_id,
		"status": updated_status,
	}


@frappe.whitelist()
def unassign_worker(allocation_name):
	"""Cancel a Staff Allocation and return the updated Manpower Request status."""
	allocation = frappe.get_doc("Staff Allocation", allocation_name)
	request_name = allocation.manpower_request

	if allocation.status != "Cancelled":
		allocation.status = "Cancelled"
		allocation.save()

	updated_status = frappe.db.get_value("Manpower Request", request_name, "status")
	return {
		"allocation": allocation.name,
		"manpower_request": request_name,
		"status": updated_status,
	}


@frappe.whitelist()
def quick_create_leave(worker, from_date, to_date, reason=None):
	"""Create an Approved Staff Leave record for a worker."""
	worker_id = _resolve_worker(worker)

	leave = frappe.get_doc(
		{
			"doctype": "Staff Leave",
			"worker": worker_id,
			"from_date": from_date,
			"to_date": to_date,
			"reason": reason or "",
			"status": "Approved",
		}
	)
	leave.insert()

	return {
		"name": leave.name,
		"worker": leave.worker,
		"from_date": leave.from_date,
		"to_date": leave.to_date,
		"reason": leave.reason,
		"status": leave.status,
	}
