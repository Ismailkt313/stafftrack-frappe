# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today
from stafftrack.stafftrack.report.worker_utilization import worker_utilization


class TestWorkerUtilization(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.delete("Staff Allocation")
		frappe.db.delete("Staff Leave")
		frappe.db.delete("Manpower Request")
		frappe.db.delete("Staff Worker")

		self.d1 = add_days(today(), 1)
		self.d2 = add_days(today(), 2)
		self.d4 = add_days(today(), 4)
		self.d5 = add_days(today(), 5)
		self.d6 = add_days(today(), 6)
		self.d10 = add_days(today(), 10)

		self.elec = frappe.get_doc(
			{
				"doctype": "Staff Worker",
				"worker_name": "Util Electrician",
				"role": "Electrician",
				"status": "Active",
			}
		).insert()

		self.plumber = frappe.get_doc(
			{
				"doctype": "Staff Worker",
				"worker_name": "Util Plumber",
				"role": "Plumber",
				"status": "Active",
			}
		).insert()

		self.inactive = frappe.get_doc(
			{
				"doctype": "Staff Worker",
				"worker_name": "Util Inactive",
				"role": "Electrician",
				"status": "Inactive",
			}
		).insert()

		self.req = frappe.get_doc(
			{
				"doctype": "Manpower Request",
				"project_name": "Util Project",
				"role_required": "Electrician",
				"headcount_required": 1,
				"start_date": self.d1,
				"end_date": self.d10,
			}
		).insert()

		# Allocation spans d2..d6 (5 days), clipped to d1..d5 -> 4 days (d2,d3,d4,d5)
		frappe.get_doc(
			{
				"doctype": "Staff Allocation",
				"manpower_request": self.req.name,
				"worker": self.elec.name,
				"start_date": self.d2,
				"end_date": self.d6,
				"status": "Assigned",
			}
		).insert()

		# Approved leave for plumber on d2..d4 (3 days)
		frappe.get_doc(
			{
				"doctype": "Staff Leave",
				"worker": self.plumber.name,
				"from_date": self.d2,
				"to_date": self.d4,
				"status": "Approved",
			}
		).insert()

	def test_execute_report_and_filters(self):
		columns, data, _, chart, summary = worker_utilization.execute(
			{"from_date": self.d1, "to_date": self.d5}
		)

		self.assertEqual(
			[c["fieldname"] for c in columns],
			["worker", "skill", "assigned_projects", "allocated_days", "leave_days", "utilization_pct"],
		)
		# Active workers only (inactive excluded)
		self.assertEqual(len(data), 2)

		elec_row = next(r for r in data if r["worker"] == self.elec.name)
		self.assertEqual(elec_row["skill"], "Electrician")
		self.assertEqual(elec_row["assigned_projects"], 1)
		self.assertEqual(elec_row["allocated_days"], 4)
		self.assertEqual(elec_row["leave_days"], 0)
		self.assertEqual(elec_row["utilization_pct"], 80.0)

		plumber_row = next(r for r in data if r["worker"] == self.plumber.name)
		self.assertEqual(plumber_row["leave_days"], 3)
		self.assertEqual(plumber_row["allocated_days"], 0)
		self.assertEqual(plumber_row["utilization_pct"], 0.0)

		self.assertEqual(chart["type"], "bar")
		self.assertEqual(len(chart["data"]["datasets"]), 2)

		summary_map = {s["label"]: s["value"] for s in summary}
		self.assertEqual(summary_map["Total Workers"], 2)
		self.assertEqual(summary_map["Total Allocated Days"], 4)
		self.assertEqual(summary_map["Total Leave Days"], 3)
		self.assertEqual(summary_map["Avg Utilization %"], 40.0)

		# Skill filter narrows results
		_, filtered_data, _, _, _ = worker_utilization.execute(
			{"from_date": self.d1, "to_date": self.d5, "skill": "Electrician"}
		)
		self.assertEqual(len(filtered_data), 1)
		self.assertEqual(filtered_data[0]["worker"], self.elec.name)

	def test_invalid_date_range_throws(self):
		self.assertRaises(
			frappe.ValidationError,
			worker_utilization.execute,
			{"from_date": self.d5, "to_date": self.d1},
		)
