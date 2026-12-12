# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cint, today
from stafftrack.stafftrack.doctype.staff_allocation.staff_allocation import (
	find_overlapping_allocation,
	find_overlapping_allocations,
	find_overlapping_leave,
)

ALLOCATION_MANAGER_ROLES = {"System Manager", "Allocation Manager"}


def _is_allocation_manager(user=None):
	roles = set(frappe.get_roles(user or frappe.session.user))
	return bool(roles & ALLOCATION_MANAGER_ROLES)


def _require_allocation_manager():
	if not _is_allocation_manager():
		frappe.throw(
			_("Only Allocation Manager or System Manager can perform this action."),
			frappe.PermissionError,
		)


def _publish_board_updated():
	frappe.publish_realtime("stafftrack_board_updated", after_commit=True)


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
	"""Return Manpower Request records, assigned workers, KPI metrics, and pending leave count."""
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
	deployed_workers = set()
	for alloc in allocations:
		by_request.setdefault(alloc.manpower_request, []).append(alloc)
		if alloc.worker:
			deployed_workers.add(alloc.worker)

	open_slots_needed = 0
	for req in requests:
		assigned = by_request.get(req.name, [])
		req["assigned_count"] = len(assigned)
		req["assigned_workers"] = assigned
		required = max(0, cint(req.headcount_required))
		open_slots_needed += max(0, required - req["assigned_count"])

	current_date = today()
	active_workforce = frappe.db.count("Staff Worker", {"status": "Active"})
	on_leave_rows = frappe.db.sql(
		"""
		SELECT COUNT(DISTINCT worker) AS cnt
		FROM `tabStaff Leave`
		WHERE status = 'Approved'
		  AND from_date <= %(today)s
		  AND to_date >= %(today)s
		""",
		{"today": current_date},
		as_dict=True,
	)
	on_leave_today = cint(on_leave_rows[0].cnt) if on_leave_rows else 0

	pending_leave_count = (
		frappe.db.count("Staff Leave", {"status": "Pending"}) if _is_allocation_manager() else 0
	)

	return {
		"requests": requests,
		"kpis": {
			"active_workforce": active_workforce,
			"currently_deployed": len(deployed_workers),
			"on_leave_today": on_leave_today,
			"open_slots_needed": open_slots_needed,
		},
		"pending_leave_count": pending_leave_count,
	}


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
	_require_allocation_manager()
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
	_publish_board_updated()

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
	_require_allocation_manager()
	allocation = frappe.get_doc("Staff Allocation", allocation_name)
	request_name = allocation.manpower_request

	if allocation.status != "Cancelled":
		allocation.status = "Cancelled"
		allocation.save()

	_publish_board_updated()

	updated_status = frappe.db.get_value("Manpower Request", request_name, "status")
	return {
		"allocation": allocation.name,
		"manpower_request": request_name,
		"status": updated_status,
	}


@frappe.whitelist()
def quick_create_leave(worker, from_date, to_date, reason=None):
	"""Create a Staff Leave record (Approved for managers, Pending for staff)."""
	frappe.has_permission("Staff Leave", "create", throw=True)
	worker_id = _resolve_worker(worker)
	leave_status = "Approved" if _is_allocation_manager() else "Pending"

	leave = frappe.get_doc(
		{
			"doctype": "Staff Leave",
			"worker": worker_id,
			"from_date": from_date,
			"to_date": to_date,
			"reason": reason or "",
			"status": leave_status,
		}
	)
	leave.insert()
	_publish_board_updated()

	return {
		"name": leave.name,
		"worker": leave.worker,
		"from_date": leave.from_date,
		"to_date": leave.to_date,
		"reason": leave.reason,
		"status": leave.status,
	}


@frappe.whitelist()
def get_pending_leaves():
	"""Return all Pending Staff Leave requests for Allocation/System Managers."""
	_require_allocation_manager()
	return frappe.db.sql(
		"""
		SELECT
			sl.name,
			sl.worker,
			sl.from_date,
			sl.to_date,
			sl.reason,
			sl.status,
			sw.worker_name,
			sw.role,
			sw.phone
		FROM `tabStaff Leave` sl
		LEFT JOIN `tabStaff Worker` sw ON sw.name = sl.worker
		WHERE sl.status = 'Pending'
		ORDER BY sl.from_date ASC, sl.creation ASC
		""",
		as_dict=True,
	)


@frappe.whitelist()
def approve_leave(leave_name, force_unassign=0):
	"""Approve a Staff Leave, checking for overlapping Assigned allocations unless forced."""
	_require_allocation_manager()
	leave = frappe.get_doc("Staff Leave", leave_name)

	conflicts = find_overlapping_allocations(leave.worker, leave.from_date, leave.to_date)
	if conflicts and not cint(force_unassign):
		return {
			"conflict": True,
			"allocations": conflicts,
		}

	unassigned = []
	for conflict in conflicts:
		alloc = frappe.get_doc("Staff Allocation", conflict.name)
		if alloc.status != "Cancelled":
			alloc.status = "Cancelled"
			alloc.save()
			unassigned.append(alloc.name)

	leave.status = "Approved"
	leave.save()
	_publish_board_updated()

	return {
		"conflict": False,
		"leave": leave.name,
		"status": leave.status,
		"unassigned_allocations": unassigned,
	}


@frappe.whitelist()
def reject_leave(leave_name):
	"""Reject a Pending Staff Leave."""
	_require_allocation_manager()
	leave = frappe.get_doc("Staff Leave", leave_name)
	leave.status = "Rejected"
	leave.save()
	_publish_board_updated()

	return {
		"leave": leave.name,
		"status": leave.status,
	}
