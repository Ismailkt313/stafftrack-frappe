# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = filters or {}
	columns = get_columns()
	data = get_data(filters)
	chart = get_chart_data(data)
	report_summary = get_report_summary(data)
	return columns, data, None, chart, report_summary


def get_columns():
	return [
		{
			"label": _("Work Order"),
			"fieldname": "work_order",
			"fieldtype": "Link",
			"options": "Work Order",
			"width": 140,
		},
		{
			"label": _("Title"),
			"fieldname": "work_order_title",
			"fieldtype": "Data",
			"width": 170,
		},
		{
			"label": _("Client"),
			"fieldname": "client",
			"fieldtype": "Link",
			"options": "client",
			"width": 140,
		},
		{
			"label": _("Status"),
			"fieldname": "status",
			"fieldtype": "Data",
			"width": 100,
		},
		{
			"label": _("Start Date"),
			"fieldname": "start_date",
			"fieldtype": "Date",
			"width": 105,
		},
		{
			"label": _("End Date"),
			"fieldname": "end_date",
			"fieldtype": "Date",
			"width": 105,
		},
		{
			"label": _("Required"),
			"fieldname": "required_workers",
			"fieldtype": "Int",
			"width": 90,
		},
		{
			"label": _("Allocated Workers"),
			"fieldname": "allocated_workers_count",
			"fieldtype": "Int",
			"width": 135,
		},
		{
			"label": _("Allocations"),
			"fieldname": "total_allocations",
			"fieldtype": "Int",
			"width": 100,
		},
		{
			"label": _("Total Hours"),
			"fieldname": "total_hours",
			"fieldtype": "Float",
			"width": 110,
		},
		{
			"label": _("Budget"),
			"fieldname": "budget",
			"fieldtype": "Currency",
			"width": 120,
		},
		{
			"label": _("Allocated Labour Cost"),
			"fieldname": "total_allocated_labour_cost",
			"fieldtype": "Currency",
			"width": 160,
		},
		{
			"label": _("Variance"),
			"fieldname": "variance",
			"fieldtype": "Currency",
			"width": 120,
		},
		{
			"label": _("Utilization (%)"),
			"fieldname": "utilization",
			"fieldtype": "Percent",
			"width": 120,
		},
	]


def get_data(filters):
	conditions = []
	params = {}

	if filters.get("work_order"):
		conditions.append("wo.name = %(work_order)s")
		params["work_order"] = filters["work_order"]

	if filters.get("client"):
		conditions.append("wo.client = %(client)s")
		params["client"] = filters["client"]

	if filters.get("status"):
		conditions.append("wo.status = %(status)s")
		params["status"] = filters["status"]

	if filters.get("from_date"):
		conditions.append("wo.end_date >= %(from_date)s")
		params["from_date"] = filters["from_date"]

	if filters.get("to_date"):
		conditions.append("wo.start_date <= %(to_date)s")
		params["to_date"] = filters["to_date"]

	where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""

	work_orders = frappe.db.sql(
		f"""
		SELECT
			wo.name AS work_order,
			wo.work_order_title,
			wo.client,
			wo.status,
			wo.start_date,
			wo.end_date,
			wo.required_workers,
			wo.budget,
			wo.estimated_labour_cost
		FROM `tabWork Order` wo
		{where_clause}
		ORDER BY wo.creation DESC
		""",
		params,
		as_dict=True,
	)

	if not work_orders:
		return []

	wo_names = [wo.work_order for wo in work_orders]

	# Determine column name for total labour cost
	columns = frappe.db.get_table_columns("Manpower Allocation") or []
	cost_col = "total_labour_cost" if "total_labour_cost" in columns else "total_labor_cost"

	allocations = frappe.db.sql(
		f"""
		SELECT
			work_order,
			worker,
			hours_per_day,
			working_days,
			total_hours,
			{cost_col} AS total_labour_cost
		FROM `tabManpower Allocation`
		WHERE work_order IN %(wo_names)s
		  AND docstatus < 2
		""",
		{"wo_names": tuple(wo_names)},
		as_dict=True,
	)

	alloc_map = {}
	for a in allocations:
		wo_name = a.work_order
		if wo_name not in alloc_map:
			alloc_map[wo_name] = {
				"workers": set(),
				"allocations_count": 0,
				"total_hours": 0.0,
				"total_cost": 0.0,
			}
		alloc_map[wo_name]["workers"].add(a.worker)
		alloc_map[wo_name]["allocations_count"] += 1
		alloc_map[wo_name]["total_hours"] += flt(a.total_hours)
		alloc_map[wo_name]["total_cost"] += flt(a.total_labour_cost)

	data = []
	for wo in work_orders:
		stats = alloc_map.get(
			wo.work_order,
			{"workers": set(), "allocations_count": 0, "total_hours": 0.0, "total_cost": 0.0},
		)
		total_cost = flt(stats["total_cost"])
		budget = flt(wo.budget)
		variance = budget - total_cost
		utilization = (total_cost / budget * 100.0) if budget > 0 else 0.0

		data.append(
			{
				"work_order": wo.work_order,
				"work_order_title": wo.work_order_title,
				"client": wo.client,
				"status": wo.status,
				"start_date": wo.start_date,
				"end_date": wo.end_date,
				"required_workers": wo.required_workers or 0,
				"allocated_workers_count": len(stats["workers"]),
				"total_allocations": stats["allocations_count"],
				"total_hours": flt(stats["total_hours"], 2),
				"budget": budget,
				"estimated_labour_cost": flt(wo.estimated_labour_cost),
				"total_allocated_labour_cost": total_cost,
				"variance": variance,
				"utilization": flt(utilization, 1),
			}
		)

	return data


def get_chart_data(data):
	if not data:
		return None

	chart_rows = data[:10]
	labels = [r["work_order"] for r in chart_rows]
	budget_values = [r["budget"] for r in chart_rows]
	cost_values = [r["total_allocated_labour_cost"] for r in chart_rows]

	return {
		"data": {
			"labels": labels,
			"datasets": [
				{"name": _("Budget"), "values": budget_values},
				{"name": _("Allocated Cost"), "values": cost_values},
			],
		},
		"type": "bar",
		"colors": ["#5e64ff", "#ffa00a"],
	}


def get_report_summary(data):
	if not data:
		return []

	total_wos = len(data)
	total_budget = sum(flt(r["budget"]) for r in data)
	total_cost = sum(flt(r["total_allocated_labour_cost"]) for r in data)
	total_hours = sum(flt(r["total_hours"]) for r in data)
	total_manpower = sum(r["allocated_workers_count"] for r in data)

	return [
		{"value": total_wos, "label": _("Total Work Orders"), "datatype": "Int"},
		{"value": total_manpower, "label": _("Total Workers Allocated"), "datatype": "Int"},
		{"value": total_hours, "label": _("Total Allocated Hours"), "datatype": "Float"},
		{"value": total_budget, "label": _("Total Budget"), "datatype": "Currency"},
		{
			"value": total_cost,
			"label": _("Total Labour Cost"),
			"datatype": "Currency",
			"indicator": "Green" if total_cost <= total_budget else "Red",
		},
	]
