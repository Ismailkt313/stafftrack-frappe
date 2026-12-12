# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate


class WorkOrder(Document):
	def validate(self):
		self.validate_client()
		self.validate_dates()
		self.validate_budget()
		self.calculate_allocated_labour_cost()

	def validate_client(self):
		if not self.client:
			frappe.throw(_("Client is required."), frappe.ValidationError)

	def validate_dates(self):
		if self.start_date and self.end_date:
			if getdate(self.end_date) < getdate(self.start_date):
				frappe.throw(
					_("End Date cannot be before Start Date."),
					frappe.ValidationError,
				)

	def validate_budget(self):
		if self.budget is not None and flt(self.budget) < 0:
			frappe.throw(_("Budget cannot be negative."), frappe.ValidationError)
		if self.estimated_labour_cost is not None and flt(self.estimated_labour_cost) < 0:
			frappe.throw(
				_("Estimated Labour Cost cannot be negative."),
				frappe.ValidationError,
			)
		if self.required_workers is not None and int(self.required_workers) < 0:
			frappe.throw(
				_("Required Workers cannot be negative."),
				frappe.ValidationError,
			)

	def calculate_allocated_labour_cost(self):
		if not self.name or self.is_new():
			self.total_allocated_labour_cost = flt(self.total_allocated_labour_cost or 0)
			return

		total_cost = get_work_order_allocated_cost(self.name)
		self.total_allocated_labour_cost = flt(total_cost)


def get_work_order_allocated_cost(work_order_name, exclude_alloc_name=None):
	if not work_order_name:
		return 0.0

	columns = frappe.db.get_table_columns("Manpower Allocation") or []
	cost_col = "total_labour_cost" if "total_labour_cost" in columns else "total_labor_cost"

	query = f"""
		SELECT COALESCE(SUM({cost_col}), 0) as total_cost
		FROM `tabManpower Allocation`
		WHERE work_order = %s AND docstatus < 2
	"""
	params = [work_order_name]
	if exclude_alloc_name:
		query += " AND name != %s"
		params.append(exclude_alloc_name)

	res = frappe.db.sql(query, params, as_dict=True)
	return flt(res[0].total_cost) if res else 0.0


def update_work_order_allocated_cost(work_order_name, exclude_alloc_name=None):
	if not work_order_name:
		return

	total_cost = get_work_order_allocated_cost(work_order_name, exclude_alloc_name=exclude_alloc_name)
	frappe.db.set_value(
		"Work Order",
		work_order_name,
		"total_allocated_labour_cost",
		total_cost,
		update_modified=False,
	)
