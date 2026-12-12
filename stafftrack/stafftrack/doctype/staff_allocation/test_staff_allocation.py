# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today
from stafftrack import api
from stafftrack.setup import ensure_roles


class TestStaffAllocation(IntegrationTestCase):
	def setUp(self):
		ensure_roles()
		frappe.set_user("Administrator")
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

	def tearDown(self):
		frappe.set_user("Administrator")

	def _ensure_test_user(self, email, role):
		if frappe.db.exists("User", email):
			return email
		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": role,
				"enabled": 1,
				"user_type": "System User",
				"send_welcome_email": 0,
				"roles": [{"role": role}],
			}
		).insert(ignore_permissions=True)
		return user.name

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
		api.quick_create_leave(self.worker_1.name, "2026-12-15", "2026-12-16", reason="Medical")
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

		# Leave today for KPI verification
		current_day = today()
		api.quick_create_leave(self.worker_2.name, current_day, current_day, reason="Today test")

		# Board data & KPIs check
		board = api.get_board_data()
		req1_row = next(r for r in board["requests"] if r["name"] == self.req_1.name)
		self.assertEqual(req1_row["assigned_count"], 2)
		self.assertEqual(len(req1_row["assigned_workers"]), 2)
		self.assertEqual(board["kpis"]["active_workforce"], 2)
		self.assertEqual(board["kpis"]["currently_deployed"], 2)
		self.assertEqual(board["kpis"]["on_leave_today"], 1)
		self.assertEqual(board["kpis"]["open_slots_needed"], 1)

		# Unassign drops back to Partially Filled
		res_unassign = api.unassign_worker(res1["allocation"])
		self.assertEqual(res_unassign["status"], "Partially Filled")

		# Delete second allocation drops back to Open
		frappe.delete_doc("Staff Allocation", res2["allocation"])
		self.assertEqual(
			frappe.db.get_value("Manpower Request", self.req_1.name, "status"),
			"Open",
		)

	def test_reverse_conflict_leave_approval(self):
		assign_res = api.assign_worker(self.req_2.name, self.worker_1.name)
		self.assertEqual(assign_res["status"], "Fulfilled")

		leave = frappe.get_doc(
			{
				"doctype": "Staff Leave",
				"worker": self.worker_1.name,
				"from_date": "2026-12-17",
				"to_date": "2026-12-18",
				"reason": "Emergency",
				"status": "Pending",
			}
		).insert()

		# Without force_unassign, conflict must be returned without approving
		res_conflict = api.approve_leave(leave.name, force_unassign=0)
		self.assertTrue(res_conflict["conflict"])
		self.assertEqual(len(res_conflict["allocations"]), 1)
		self.assertEqual(res_conflict["allocations"][0]["project_name"], "Infopark Annex")
		self.assertEqual(frappe.db.get_value("Staff Leave", leave.name, "status"), "Pending")

		# With force_unassign=1, approve leave, cancel allocation, reopen request
		res_forced = api.approve_leave(leave.name, force_unassign=1)
		self.assertFalse(res_forced["conflict"])
		self.assertEqual(frappe.db.get_value("Staff Leave", leave.name, "status"), "Approved")
		self.assertEqual(
			frappe.db.get_value("Staff Allocation", assign_res["allocation"], "status"),
			"Cancelled",
		)
		self.assertEqual(
			frappe.db.get_value("Manpower Request", self.req_2.name, "status"),
			"Open",
		)

	def test_rbac_enforcement(self):
		pm_user = self._ensure_test_user("test_pm@stafftrack.com", "Project Manager")
		ops_user = self._ensure_test_user("test_ops@stafftrack.com", "Allocation Manager")
		worker_user = self._ensure_test_user("test_worker@stafftrack.com", "Staff Worker")

		# Project Manager cannot assign, unassign, or approve leave
		frappe.set_user(pm_user)
		self.assertRaises(frappe.PermissionError, api.assign_worker, self.req_1.name, self.worker_1.name)
		self.assertRaises(frappe.PermissionError, api.get_pending_leaves)
		self.assertTrue(frappe.has_permission("Manpower Request", "create"))
		self.assertTrue(frappe.has_permission("Staff Allocation", "read"))
		self.assertFalse(frappe.has_permission("Staff Allocation", "write"))

		# Staff Worker can create/read own Staff Leave and read Staff Allocation
		frappe.set_user(worker_user)
		own_leave = api.quick_create_leave(self.worker_1.name, "2026-12-21", "2026-12-22", "Rest")
		self.assertEqual(own_leave["status"], "Pending")
		self.assertTrue(frappe.has_permission("Staff Leave", "read", doc=own_leave["name"]))
		self.assertTrue(frappe.has_permission("Staff Allocation", "read"))
		self.assertFalse(frappe.has_permission("Staff Allocation", "create"))

		# Allocation Manager can assign, unassign, and approve/reject leaves
		frappe.set_user(ops_user)
		res = api.assign_worker(self.req_1.name, self.worker_1.name)
		self.assertEqual(res["status"], "Partially Filled")
		unassign_res = api.unassign_worker(res["allocation"])
		self.assertEqual(unassign_res["status"], "Open")
		approve_res = api.approve_leave(own_leave["name"])
		self.assertFalse(approve_res["conflict"])
