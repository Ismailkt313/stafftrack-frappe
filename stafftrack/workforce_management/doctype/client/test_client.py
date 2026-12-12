import frappe
from frappe.tests import IntegrationTestCase


class IntegrationTestclient(IntegrationTestCase):
	def setUp(self):
		super().setUp()
		frappe.db.delete("client")

	def tearDown(self):
		frappe.db.rollback()
		super().tearDown()

	def test_client_name_required(self):
		c = frappe.get_doc({
			"doctype": "client",
			"client_name": "",
		})
		self.assertRaises(frappe.ValidationError, c.insert)

	def test_invalid_email(self):
		c = frappe.get_doc({
			"doctype": "client",
			"client_name": "Global Logistics",
			"email": "bad-email",
		})
		self.assertRaises(frappe.ValidationError, c.insert)

	def test_valid_client(self):
		c = frappe.get_doc({
			"doctype": "client",
			"client_name": "Global Logistics",
			"contact_person": "Sarah Connor",
			"email": "sarah@global.com",
			"phone": "555-0199",
			"location": "Sector 4",
			"is_active": 1,
		}).insert()
		self.assertEqual(c.name, "Global Logistics")
		self.assertEqual(c.is_active, 1)
