# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate
from stafftrack.stafftrack.doctype.staff_allocation.staff_allocation import (
	find_overlapping_allocations,
)


class StaffLeave(Document):
	def validate(self):
		if self.from_date and self.to_date and getdate(self.from_date) > getdate(self.to_date):
			frappe.throw(_("From Date cannot be after To Date."))

	def on_update(self):
		if self.status != "Approved" or not (self.worker and self.from_date and self.to_date):
			return

		conflicts = find_overlapping_allocations(self.worker, self.from_date, self.to_date)
		if conflicts:
			removed_projects = []
			for conflict in conflicts:
				removed_projects.append(conflict.project_name or conflict.manpower_request)
				frappe.delete_doc("Staff Allocation", conflict.name, ignore_permissions=True)

			worker_label = frappe.db.get_value("Staff Worker", self.worker, "worker_name") or self.worker
			frappe.msgprint(
				_("Removed conflicting allocation(s) for {0}: {1}.").format(
					worker_label, ", ".join(removed_projects)
				),
				alert=True,
				indicator="orange",
			)

		frappe.publish_realtime("stafftrack_board_updated", after_commit=True)
