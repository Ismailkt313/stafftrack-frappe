import frappe
from frappe.tests import IntegrationTestCase
from stafftrack.workforce_management.report.manpower_and_labour_cost_by_work_order.manpower_and_labour_cost_by_work_order import (
	execute as execute_labour_cost_report,
)


class IntegrationTestWorkOrder(IntegrationTestCase):
	def setUp(self):
		super().setUp()
		frappe.db.delete("Manpower Allocation")
		frappe.db.delete("Work Order")
		frappe.db.delete("Worker")
		frappe.db.delete("client")

		self.client = frappe.get_doc({
			"doctype": "client",
			"client_name": "Acme Builders",
			"email": "acme@example.com",
			"is_active": 1,
		}).insert(ignore_permissions=True)

		self.worker1 = frappe.get_doc({
			"doctype": "Worker",
			"worker_name": "Worker One",
			"hourly_rate": 30.0,
			"is_active": 1,
		}).insert(ignore_permissions=True)

		self.worker2 = frappe.get_doc({
			"doctype": "Worker",
			"worker_name": "Worker Two",
			"hourly_rate": 40.0,
			"is_active": 1,
		}).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.db.rollback()
		super().tearDown()

	def test_client_is_required(self):
		"""Work order without client should raise ValidationError."""
		wo = frappe.get_doc({
			"doctype": "Work Order",
			"work_order_title": "Site Construction",
			"client": "",
			"status": "Open",
		})
		self.assertRaises(frappe.ValidationError, wo.insert)

	def test_invalid_dates_end_before_start(self):
		"""End date before start date should raise ValidationError."""
		wo = frappe.get_doc({
			"doctype": "Work Order",
			"work_order_title": "Site Construction",
			"client": self.client.name,
			"start_date": "2026-11-10",
			"end_date": "2026-11-05",
		})
		self.assertRaises(frappe.ValidationError, wo.insert)

	def test_negative_budget(self):
		"""Negative budget should raise ValidationError."""
		wo = frappe.get_doc({
			"doctype": "Work Order",
			"work_order_title": "Site Construction",
			"client": self.client.name,
			"budget": -500.0,
		})
		self.assertRaises(frappe.ValidationError, wo.insert)

	def test_negative_required_workers(self):
		"""Negative required workers should raise ValidationError."""
		wo = frappe.get_doc({
			"doctype": "Work Order",
			"work_order_title": "Site Construction",
			"client": self.client.name,
			"required_workers": -2,
		})
		self.assertRaises(frappe.ValidationError, wo.insert)

	def test_multiple_allocations_accumulate_cost(self):
		"""Multiple allocations for a work order correctly accumulate total allocated cost."""
		wo = frappe.get_doc({
			"doctype": "Work Order",
			"work_order_title": "Multi-Worker Project",
			"client": self.client.name,
			"budget": 10000.0,
		}).insert()

		# Allocation 1: 5 days * 8 hrs * $30 = $1200
		frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": wo.name,
			"worker": self.worker1.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-05",
			"hours_per_day": 8.0,
			"hourly_rate": 30.0,
		}).insert()

		# Allocation 2: 3 days * 8 hrs * $40 = $960
		frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": wo.name,
			"worker": self.worker2.name,
			"start_date": "2026-11-06",
			"end_date": "2026-11-08",
			"hours_per_day": 8.0,
			"hourly_rate": 40.0,
		}).insert()

		wo.reload()
		self.assertEqual(wo.total_allocated_labour_cost, 2160.0)

	def test_valid_work_order_creation(self):
		"""Valid work order creates successfully with default status."""
		wo = frappe.get_doc({
			"doctype": "Work Order",
			"work_order_title": "Warehouse Maintenance",
			"client": self.client.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-15",
			"budget": 5000.0,
		}).insert()
		self.assertTrue(wo.name)
		self.assertEqual(wo.status, "Draft")
		self.assertEqual(wo.total_allocated_labour_cost, 0.0)

	def test_report_manpower_and_labour_cost(self):
		"""Test Manpower and Labour Cost by Work Order report calculations."""
		wo = frappe.get_doc({
			"doctype": "Work Order",
			"work_order_title": "Downtown Office Build",
			"client": self.client.name,
			"status": "In Progress",
			"start_date": "2026-11-01",
			"end_date": "2026-11-30",
			"budget": 10000.0,
			"required_workers": 2,
		}).insert()

		# Allocation 1: 5 days * 8h * $30 = $1200
		frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": wo.name,
			"worker": self.worker1.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-05",
			"hours_per_day": 8.0,
			"hourly_rate": 30.0,
		}).insert()

		# Allocation 2: 3 days * 8h * $40 = $960
		frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": wo.name,
			"worker": self.worker2.name,
			"start_date": "2026-11-06",
			"end_date": "2026-11-08",
			"hours_per_day": 8.0,
			"hourly_rate": 40.0,
		}).insert()

		columns, data, message, chart, report_summary = execute_labour_cost_report({"work_order": wo.name})

		self.assertTrue(len(columns) > 0)
		self.assertEqual(len(data), 1)

		row = data[0]
		self.assertEqual(row["work_order"], wo.name)
		self.assertEqual(row["allocated_workers_count"], 2)
		self.assertEqual(row["total_allocations"], 2)
		self.assertEqual(row["total_hours"], 64.0)
		self.assertEqual(row["budget"], 10000.0)
		self.assertEqual(row["total_allocated_labour_cost"], 2160.0)
		self.assertEqual(row["variance"], 7840.0)
		self.assertEqual(row["utilization"], 21.6)

		self.assertIsNotNone(chart)
		self.assertEqual(len(report_summary), 5)

	def test_report_filters_by_client_and_status(self):
		"""Test report filtering by client and status."""
		other_client = frappe.get_doc({
			"doctype": "client",
			"client_name": "Zenith Properties",
			"is_active": 1,
		}).insert()

		wo1 = frappe.get_doc({
			"doctype": "Work Order",
			"work_order_title": "Project Alpha",
			"client": self.client.name,
			"status": "Open",
			"budget": 5000.0,
		}).insert()

		wo2 = frappe.get_doc({
			"doctype": "Work Order",
			"work_order_title": "Project Beta",
			"client": other_client.name,
			"status": "Completed",
			"budget": 8000.0,
		}).insert()

		# Filter by client
		_, data_client, _, _, _ = execute_labour_cost_report({"client": other_client.name})
		self.assertEqual(len(data_client), 1)
		self.assertEqual(data_client[0]["work_order"], wo2.name)

		# Filter by status
		_, data_status, _, _, _ = execute_labour_cost_report({"status": "Open"})
		wo_names = [d["work_order"] for d in data_status]
		self.assertIn(wo1.name, wo_names)
		self.assertNotIn(wo2.name, wo_names)
