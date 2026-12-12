import frappe
from frappe.tests import IntegrationTestCase


class IntegrationTestWorker(IntegrationTestCase):
	def setUp(self):
		super().setUp()
		frappe.db.delete("Worker")

	def tearDown(self):
		frappe.db.rollback()
		super().tearDown()

	def test_worker_required_fields(self):
		"""Worker name and hourly rate are required."""
		w = frappe.get_doc({
			"doctype": "Worker",
			"worker_name": "",
			"hourly_rate": 50.0,
		})
		self.assertRaises(frappe.ValidationError, w.insert)

	def test_negative_hourly_rate(self):
		"""Negative hourly rate should raise ValidationError."""
		w = frappe.get_doc({
			"doctype": "Worker",
			"worker_name": "Bob Builder",
			"hourly_rate": -15.0,
		})
		self.assertRaises(frappe.ValidationError, w.insert)

	def test_default_is_active(self):
		"""Worker should default to active (is_active = 1)."""
		w = frappe.get_doc({
			"doctype": "Worker",
			"worker_name": "Alice Mason",
			"hourly_rate": 45.0,
		}).insert()
		self.assertEqual(w.is_active, 1)

	def test_invalid_email(self):
		"""Invalid email format should raise ValidationError."""
		w = frappe.get_doc({
			"doctype": "Worker",
			"worker_name": "David Smith",
			"hourly_rate": 30.0,
			"email": "not-a-valid-email",
		})
		self.assertRaises(frappe.ValidationError, w.insert)
