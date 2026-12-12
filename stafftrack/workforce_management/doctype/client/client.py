# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import validate_email_address


class client(Document):
	def validate(self):
		self.validate_email()

	def validate_email(self):
		if self.email:
			validate_email_address(self.email, throw=True)
