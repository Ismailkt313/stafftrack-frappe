# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from stafftrack import api


class TestStaffAllocation(IntegrationTestCase):
	def setUp(self):
		frappe.db.delete("Staff Allocation")
		frappe.db.delete("Staff Leave")
		frappe.db.delete("Manpower Request")
		frappe.db.delete("Staff Worker")

		self.worker_1 = frappe.get_doc(
			{
				"doctype": "Staff Worker",
				"worker_name": "Test Electrician 1",
				"role": "Electrician",
				"phone": "9999900001",
				"status": "Active",
			}
		).insert()

		self.worker_2 = frappe.get_doc(
			{
				"doctype": "Staff Worker",
				"worker_name": "Test Electrician 2",
				"role": "Electrician",
				"phone": "9999900002",
				"status": "Active",
			}
		).insert()

		self.inactive_worker = frappe.get_doc(
			{
				"doctype": "Staff Worker",
				"worker_name": "Test Inactive Electrician",
				"role": "Electrician",
				"phone": "9999900003",
				"status": "Inactive",
			}
		).insert()

		self.req_1 = frappe.get_doc(
			{
				"doctype": "Manpower Request",
				"project_name": "Kochi Metro Site",
				"role_required": "Electrician",
				"headcount_required": 2,
				"start_date": "2026-12-14",
				"end_date": "2026-12-18",
			}
		).insert()

		self.req_2 = frappe.get_doc(
			{
				"doctype": "Manpower Request",
				"project_name": "Infopark Annex",
				"role_required": "Electrician",
				"headcount_required": 1,
				"start_date": "2026-12-16",
				"end_date": "2026-12-20",
			}
		).insert()

	def test_invalid_dates_blocked(self):
		alloc = frappe.get_doc(
			{
				"doctype": "Staff Allocation",
				"manpower_request": self.req_1.name,
				"worker": self.worker_1.name,
				"start_date": "2026-12-20",
				"end_date": "2026-12-15",
			}
		)
		self.assertRaises(frappe.ValidationError, alloc.insert)

	def test_approved_leave_overlap_blocked(self):
		api.quick_create_leave(
			self.worker_1.name, "2026-12-15", "2026-12-16", reason="Medical"
		)
		alloc = frappe.get_doc(
			{
				"doctype": "Staff Allocation",
				"manpower_request": self.req_1.name,
				"worker": self.worker_1.name,
				"start_date": "2026-12-14",
				"end_date": "2026-12-18",
			}
		)
		with self.assertRaises(frappe.ValidationError) as ctx:
			alloc.insert()
		self.assertIn("2026-12-15", str(ctx.exception))
		self.assertIn("2026-12-16", str(ctx.exception))

	def test_overlapping_allocation_blocked(self):
		api.assign_worker(self.req_1.name, self.worker_1.name)
		alloc_2 = frappe.get_doc(
			{
				"doctype": "Staff Allocation",
				"manpower_request": self.req_2.name,
				"worker": self.worker_1.name,
				"start_date": "2026-12-16",
				"end_date": "2026-12-20",
			}
		)
		with self.assertRaises(frappe.ValidationError) as ctx:
			alloc_2.insert()
		self.assertIn("Kochi Metro Site", str(ctx.exception))

	def test_request_status_lifecycle_and_apis(self):
		# Partially filled after 1st assignment
		res1 = api.assign_worker(self.req_1.name, self.worker_1.name)
		self.assertEqual(res1["status"], "Partially Filled")

		# Availability should exclude inactive and show worker_1 unavailable
		avail = api.get_worker_availability(self.req_2.name)
		available_names = [w["name"] for w in avail["available"]]
		unavailable_map = {w["name"]: w["reason"] for w in avail["unavailable"]}
		self.assertEqual(available_names, [self.worker_2.name])
		self.assertIn(self.worker_1.name, unavailable_map)
		self.assertIn("Kochi Metro Site", unavailable_map[self.worker_1.name])
		self.assertNotIn(self.inactive_worker.name, available_names)
		self.assertNotIn(self.inactive_worker.name, unavailable_map)

		# Fulfilled after 2nd assignment
		res2 = api.assign_worker(self.req_1.name, self.worker_2.name)
		self.assertEqual(res2["status"], "Fulfilled")

		# Board data check
		board = api.get_board_data()
		req1_row = next(r for r in board if r["name"] == self.req_1.name)
		self.assertEqual(req1_row["assigned_count"], 2)
		self.assertEqual(len(req1_row["assigned_workers"]), 2)

		# Unassign drops back to Partially Filled
		res_unassign = api.unassign_worker(res1["allocation"])
		self.assertEqual(res_unassign["status"], "Partially Filled")

		# Delete second allocation drops back to Open
		frappe.delete_doc("Staff Allocation", res2["allocation"])
		self.assertEqual(
			frappe.db.get_value("Manpower Request", self.req_1.name, "status"),
			"Open",
		)
