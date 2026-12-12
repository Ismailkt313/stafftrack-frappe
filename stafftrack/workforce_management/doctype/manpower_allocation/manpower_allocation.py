# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import date_diff, flt, getdate
from stafftrack.workforce_management.doctype.work_order.work_order import (
	update_work_order_allocated_cost,
)


class ManpowerAllocation(Document):
	def validate(self):
		self.set_default_hourly_rate()
		self.validate_required_fields()
		self.validate_worker()
		self.validate_dates()
		self.validate_hours_and_rate()
		self.calculate_cost()
		self.validate_overlap()

	def set_default_hourly_rate(self):
		if self.hourly_rate is None and self.worker:
			rate = frappe.db.get_value("Worker", self.worker, "hourly_rate")
			if rate is not None:
				self.hourly_rate = flt(rate)

	def validate_required_fields(self):
		if not self.work_order:
			frappe.throw(_("Work Order is required."), frappe.ValidationError)
		if not self.worker:
			frappe.throw(_("Worker is required."), frappe.ValidationError)

	def validate_worker(self):
		if self.worker:
			is_active = frappe.db.get_value("Worker", self.worker, "is_active")
			if is_active is not None and not is_active:
				frappe.throw(
					_("Worker {0} is inactive and cannot be allocated.").format(self.worker),
					frappe.ValidationError,
				)

	def validate_dates(self):
		if not self.start_date:
			frappe.throw(_("Start Date is required."), frappe.ValidationError)
		if not self.end_date:
			frappe.throw(_("End Date is required."), frappe.ValidationError)

		if getdate(self.end_date) < getdate(self.start_date):
			frappe.throw(
				_("End Date cannot be before Start Date."),
				frappe.ValidationError,
			)

	def validate_hours_and_rate(self):
		if self.hours_per_day is None or flt(self.hours_per_day) <= 0:
			frappe.throw(
				_("Hours Per Day must be greater than zero."),
				frappe.ValidationError,
			)
		if flt(self.hours_per_day) > 24:
			frappe.throw(
				_("Hours Per Day cannot exceed 24 hours."),
				frappe.ValidationError,
			)
		if self.hourly_rate is None or flt(self.hourly_rate) < 0:
			frappe.throw(
				_("Hourly Rate cannot be negative."),
				frappe.ValidationError,
			)

	def calculate_cost(self):
		self.working_days = date_diff(self.end_date, self.start_date) + 1
		self.total_hours = flt(self.working_days) * flt(self.hours_per_day)
		cost = flt(self.total_hours) * flt(self.hourly_rate)
		self.total_labour_cost = cost
		self.total_labor_cost = cost

	def validate_overlap(self):
		overlap = frappe.db.sql(
			"""
			SELECT name, work_order, start_date, end_date
			FROM `tabManpower Allocation`
			WHERE worker = %(worker)s
			  AND name != %(name)s
			  AND docstatus < 2
			  AND start_date <= %(end_date)s
			  AND end_date >= %(start_date)s
			LIMIT 1
			""",
			{
				"worker": self.worker,
				"name": self.name or "",
				"start_date": self.start_date,
				"end_date": self.end_date,
			},
			as_dict=True,
		)

		if overlap:
			o = overlap[0]
			frappe.throw(
				_(
					"Worker {0} is already allocated to Work Order {1} from {2} to {3} (Allocation: {4})."
				).format(self.worker, o.work_order, o.start_date, o.end_date, o.name),
				frappe.ValidationError,
			)

	def on_update(self):
		self.update_linked_work_orders()

	def on_trash(self):
		if self.work_order:
			update_work_order_allocated_cost(self.work_order, exclude_alloc_name=self.name)
		prev = self.get_doc_before_save()
		if prev and prev.work_order and prev.work_order != self.work_order:
			update_work_order_allocated_cost(prev.work_order, exclude_alloc_name=self.name)

	def after_delete(self):
		if self.work_order:
			update_work_order_allocated_cost(self.work_order)

	def update_linked_work_orders(self):
		if self.work_order:
			update_work_order_allocated_cost(self.work_order)

		prev = self.get_doc_before_save()
		if prev and prev.work_order and prev.work_order != self.work_order:
			update_work_order_allocated_cost(prev.work_order)
