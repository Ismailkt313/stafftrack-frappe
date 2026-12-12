# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate
from stafftrack.stafftrack.doctype.manpower_request.manpower_request import (
	update_manpower_request_status,
)


class StaffAllocation(Document):
	def validate(self):
		self.validate_dates()
		if self.status == "Assigned":
			self.validate_approved_leave()
			self.validate_overlapping_allocation()

	def validate_dates(self):
		if self.start_date and self.end_date and getdate(self.start_date) > getdate(self.end_date):
			frappe.throw(
				_("Start Date ({0}) cannot be after End Date ({1}).").format(self.start_date, self.end_date)
			)

	def validate_approved_leave(self):
		if not (self.worker and self.start_date and self.end_date):
			return

		leave = find_overlapping_leave(self.worker, self.start_date, self.end_date)
		if leave:
			worker_label = frappe.db.get_value("Staff Worker", self.worker, "worker_name") or self.worker
			frappe.throw(
				_("Worker {0} has an Approved Staff Leave from {1} to {2}.").format(
					worker_label, leave.from_date, leave.to_date
				)
			)

	def validate_overlapping_allocation(self):
		if not (self.worker and self.start_date and self.end_date):
			return

		conflict = find_overlapping_allocation(
			self.worker, self.start_date, self.end_date, exclude_name=self.name
		)
		if conflict:
			worker_label = frappe.db.get_value("Staff Worker", self.worker, "worker_name") or self.worker
			project = conflict.project_name or conflict.manpower_request
			frappe.throw(
				_("Worker {0} already has an Assigned allocation for {1} ({2} to {3}).").format(
					worker_label, project, conflict.start_date, conflict.end_date
				)
			)

	def after_insert(self):
		update_manpower_request_status(self.manpower_request)

	def on_update(self):
		update_manpower_request_status(self.manpower_request)
		prev = self.get_doc_before_save()
		if prev and prev.manpower_request and prev.manpower_request != self.manpower_request:
			update_manpower_request_status(prev.manpower_request)

	def on_trash(self):
		update_manpower_request_status(self.manpower_request, exclude_allocation=self.name)


def find_overlapping_leave(worker, start_date, end_date):
	"""Return the first Approved Staff Leave overlapping [start_date, end_date], if any."""
	rows = frappe.db.sql(
		"""
		SELECT name, from_date, to_date, reason
		FROM `tabStaff Leave`
		WHERE worker = %(worker)s
		  AND status = 'Approved'
		  AND from_date <= %(end_date)s
		  AND to_date >= %(start_date)s
		ORDER BY from_date ASC
		LIMIT 1
		""",
		{
			"worker": worker,
			"start_date": start_date,
			"end_date": end_date,
		},
		as_dict=True,
	)
	return rows[0] if rows else None


def find_overlapping_allocations(worker, start_date, end_date, exclude_name=None, limit=None):
	"""Return Assigned Staff Allocation rows overlapping [start_date, end_date]."""
	limit_clause = f"LIMIT {int(limit)}" if limit else ""
	return frappe.db.sql(
		f"""
		SELECT sa.name, sa.manpower_request, sa.start_date, sa.end_date, mr.project_name
		FROM `tabStaff Allocation` sa
		LEFT JOIN `tabManpower Request` mr ON mr.name = sa.manpower_request
		WHERE sa.worker = %(worker)s
		  AND sa.name != %(exclude_name)s
		  AND sa.status = 'Assigned'
		  AND sa.start_date <= %(end_date)s
		  AND sa.end_date >= %(start_date)s
		ORDER BY sa.start_date ASC
		{limit_clause}
		""",
		{
			"worker": worker,
			"exclude_name": exclude_name or "",
			"start_date": start_date,
			"end_date": end_date,
		},
		as_dict=True,
	)


def find_overlapping_allocation(worker, start_date, end_date, exclude_name=None):
	"""Return the first Assigned Staff Allocation overlapping [start_date, end_date], if any."""
	rows = find_overlapping_allocations(
		worker, start_date, end_date, exclude_name=exclude_name, limit=1
	)
	return rows[0] if rows else None
