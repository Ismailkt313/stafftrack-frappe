# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, validate_email_address


class Worker(Document):
	def validate(self):
		self.validate_rates()
		self.validate_email()

	def validate_rates(self):
		if self.hourly_rate is None:
			frappe.throw(_("Hourly Rate is required."), frappe.ValidationError)
		if flt(self.hourly_rate) < 0:
			frappe.throw(_("Hourly Rate cannot be negative."), frappe.ValidationError)

	def validate_email(self):
		if self.email:
			validate_email_address(self.email, throw=True)
