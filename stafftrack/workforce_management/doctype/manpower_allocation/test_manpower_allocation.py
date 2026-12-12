import frappe
from frappe.tests import IntegrationTestCase


class IntegrationTestManpowerAllocation(IntegrationTestCase):
	def setUp(self):
		super().setUp()
		frappe.db.delete("Manpower Allocation")
		frappe.db.delete("Work Order")
		frappe.db.delete("Worker")
		frappe.db.delete("client")

		self.client = frappe.get_doc({
			"doctype": "client",
			"client_name": "Test Client Corp",
			"email": "client@example.com",
			"phone": "1234567890",
			"location": "Downtown",
			"is_active": 1,
		}).insert(ignore_permissions=True)

		self.worker = frappe.get_doc({
			"doctype": "Worker",
			"worker_name": "John Doe",
			"hourly_rate": 50.0,
			"skills": "Carpentry, Electrical",
			"email": "johndoe@example.com",
			"is_active": 1,
		}).insert(ignore_permissions=True)

		self.worker2 = frappe.get_doc({
			"doctype": "Worker",
			"worker_name": "Sam Smith",
			"hourly_rate": 60.0,
			"skills": "Welding",
			"email": "sam@example.com",
			"is_active": 1,
		}).insert(ignore_permissions=True)

		self.inactive_worker = frappe.get_doc({
			"doctype": "Worker",
			"worker_name": "Jane Inactive",
			"hourly_rate": 40.0,
			"skills": "Plumbing",
			"email": "jane@example.com",
			"is_active": 0,
		}).insert(ignore_permissions=True)

		self.work_order = frappe.get_doc({
			"doctype": "Work Order",
			"work_order_title": "Office Renovation",
			"client": self.client.name,
			"status": "Open",
			"start_date": "2026-11-01",
			"end_date": "2026-11-30",
			"budget": 10000.0,
			"estimated_labour_cost": 8000.0,
		}).insert(ignore_permissions=True)

		self.work_order2 = frappe.get_doc({
			"doctype": "Work Order",
			"work_order_title": "Warehouse Maintenance",
			"client": self.client.name,
			"status": "Open",
			"start_date": "2026-11-01",
			"end_date": "2026-11-30",
			"budget": 5000.0,
		}).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.db.rollback()
		super().tearDown()

	def test_cost_calculation(self):
		"""Test calculation of working days, total hours, and total labour cost."""
		alloc = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-05",
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		}).insert()

		self.assertEqual(alloc.working_days, 5)
		self.assertEqual(alloc.total_hours, 40.0)
		self.assertEqual(alloc.total_labour_cost, 2000.0)

		wo = frappe.get_doc("Work Order", self.work_order.name)
		self.assertEqual(wo.total_allocated_labour_cost, 2000.0)

	def test_single_day_calculation(self):
		"""Start date == End date should count as 1 working day."""
		alloc = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-01",
			"hours_per_day": 6.0,
			"hourly_rate": 50.0,
		}).insert()

		self.assertEqual(alloc.working_days, 1)
		self.assertEqual(alloc.total_hours, 6.0)
		self.assertEqual(alloc.total_labour_cost, 300.0)

	def test_default_hourly_rate_from_worker(self):
		"""If hourly rate is not provided, defaults to worker hourly rate."""
		alloc = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-02",
			"hours_per_day": 8.0,
		}).insert()

		self.assertEqual(alloc.hourly_rate, 50.0)
		self.assertEqual(alloc.total_labour_cost, 800.0)

	def test_invalid_dates_end_before_start(self):
		"""End date before start date should raise ValidationError."""
		alloc = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-10",
			"end_date": "2026-11-05",
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		})
		self.assertRaises(frappe.ValidationError, alloc.insert)

	def test_negative_hourly_rate(self):
		"""Negative hourly rate should raise ValidationError."""
		alloc = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-05",
			"hours_per_day": 8.0,
			"hourly_rate": -25.0,
		})
		self.assertRaises(frappe.ValidationError, alloc.insert)

	def test_invalid_hours_per_day(self):
		"""Zero, negative, or > 24 hours per day should raise ValidationError."""
		alloc_zero = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-05",
			"hours_per_day": 0,
			"hourly_rate": 50.0,
		})
		self.assertRaises(frappe.ValidationError, alloc_zero.insert)

		alloc_neg = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-05",
			"hours_per_day": -4.0,
			"hourly_rate": 50.0,
		})
		self.assertRaises(frappe.ValidationError, alloc_neg.insert)

		alloc_over = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-05",
			"hours_per_day": 25.0,
			"hourly_rate": 50.0,
		})
		self.assertRaises(frappe.ValidationError, alloc_over.insert)

	def test_inactive_worker_allocation_fails(self):
		"""Allocating an inactive worker should raise ValidationError."""
		alloc = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.inactive_worker.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-05",
			"hours_per_day": 8.0,
			"hourly_rate": 40.0,
		})
		self.assertRaises(frappe.ValidationError, alloc.insert)

	def test_prevent_overlapping_allocations(self):
		"""Overlapping allocations for the same worker should be rejected."""
		frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-10",
			"end_date": "2026-11-20",
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		}).insert()

		alloc1 = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-05",
			"end_date": "2026-11-12",
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		})
		self.assertRaises(frappe.ValidationError, alloc1.insert)

		alloc2 = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-18",
			"end_date": "2026-11-25",
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		})
		self.assertRaises(frappe.ValidationError, alloc2.insert)

		alloc3 = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-12",
			"end_date": "2026-11-15",
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		})
		self.assertRaises(frappe.ValidationError, alloc3.insert)

		alloc4 = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-30",
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		})
		self.assertRaises(frappe.ValidationError, alloc4.insert)

	def test_different_workers_same_period_succeed(self):
		"""Different workers allocated for the same date period must succeed."""
		alloc1 = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-10",
			"end_date": "2026-11-20",
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		}).insert()

		alloc2 = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker2.name,
			"start_date": "2026-11-10",
			"end_date": "2026-11-20",
			"hours_per_day": 8.0,
			"hourly_rate": 60.0,
		}).insert()

		self.assertTrue(alloc1.name)
		self.assertTrue(alloc2.name)

	def test_non_overlapping_allocations_succeed(self):
		"""Allocations that do not overlap should succeed."""
		frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-10",
			"end_date": "2026-11-20",
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		}).insert()

		alloc_before = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-09",
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		}).insert()
		self.assertTrue(alloc_before.name)

		alloc_after = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-21",
			"end_date": "2026-11-30",
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		}).insert()
		self.assertTrue(alloc_after.name)

	def test_edit_existing_record_no_false_overlap(self):
		"""Updating an existing allocation must succeed without false self-overlap error."""
		alloc = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-10",
			"end_date": "2026-11-20",
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		}).insert()

		alloc.hours_per_day = 10.0
		alloc.save()
		alloc.reload()
		self.assertEqual(alloc.hours_per_day, 10.0)
		self.assertEqual(alloc.total_hours, 110.0)
		self.assertEqual(alloc.total_labour_cost, 5500.0)

		alloc.start_date = "2026-11-11"
		alloc.end_date = "2026-11-19"
		alloc.save()
		alloc.reload()
		self.assertEqual(alloc.working_days, 9)

	def test_work_order_reassignment_updates_both_costs(self):
		"""Reassigning an allocation to a different work order updates both work order totals."""
		alloc = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-05",  # $2000
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		}).insert()

		wo1 = frappe.get_doc("Work Order", self.work_order.name)
		self.assertEqual(wo1.total_allocated_labour_cost, 2000.0)

		alloc.work_order = self.work_order2.name
		alloc.save()

		wo1.reload()
		wo2 = frappe.get_doc("Work Order", self.work_order2.name)
		self.assertEqual(wo1.total_allocated_labour_cost, 0.0)
		self.assertEqual(wo2.total_allocated_labour_cost, 2000.0)

	def test_deletion_updates_work_order_cost(self):
		"""Deleting an allocation must reduce the work order total allocated labour cost."""
		alloc = frappe.get_doc({
			"doctype": "Manpower Allocation",
			"work_order": self.work_order.name,
			"worker": self.worker.name,
			"start_date": "2026-11-01",
			"end_date": "2026-11-05",
			"hours_per_day": 8.0,
			"hourly_rate": 50.0,
		}).insert()

		wo = frappe.get_doc("Work Order", self.work_order.name)
		self.assertEqual(wo.total_allocated_labour_cost, 2000.0)

		alloc.delete()
		wo.reload()
		self.assertEqual(wo.total_allocated_labour_cost, 0.0)
