# Copyright (c) 2026, ismail and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import date_diff, flt, get_first_day, get_last_day, getdate, today


def execute(filters: dict | None = None):
	filters = filters or {}
	from_date = getdate(filters.get("from_date") or get_first_day(today()))
	to_date = getdate(filters.get("to_date") or get_last_day(today()))

	if from_date > to_date:
		frappe.throw(_("From Date cannot be after To Date."))

	columns = get_columns()
	data = get_data(from_date, to_date, filters.get("skill"))
	chart = get_chart(data)
	report_summary = get_report_summary(data)
	return columns, data, None, chart, report_summary


def get_columns() -> list[dict]:
	return [
		{
			"label": _("Worker"),
			"fieldname": "worker",
			"fieldtype": "Link",
			"options": "Staff Worker",
			"width": 180,
		},
		{
			"label": _("Skill"),
			"fieldname": "skill",
			"fieldtype": "Data",
			"width": 130,
		},
		{
			"label": _("Assigned Projects"),
			"fieldname": "assigned_projects",
			"fieldtype": "Int",
			"width": 140,
		},
		{
			"label": _("Allocated Days"),
			"fieldname": "allocated_days",
			"fieldtype": "Int",
			"width": 130,
		},
		{
			"label": _("Leave Days"),
			"fieldname": "leave_days",
			"fieldtype": "Int",
			"width": 120,
		},
		{
			"label": _("Utilization %"),
			"fieldname": "utilization_pct",
			"fieldtype": "Percent",
			"width": 130,
		},
	]


def get_data(from_date, to_date, skill: str | None = None) -> list[dict]:
	worker_filters = {"status": "Active"}
	if skill:
		worker_filters["role"] = skill

	workers = frappe.get_all(
		"Staff Worker",
		filters=worker_filters,
		fields=["name", "worker_name", "role"],
		order_by="worker_name asc",
	)
	if not workers:
		return []

	worker_ids = [w.name for w in workers]
	total_days_in_range = date_diff(to_date, from_date) + 1

	allocations = frappe.get_all(
		"Staff Allocation",
		filters={
			"worker": ["in", worker_ids],
			"status": "Assigned",
			"start_date": ["<=", to_date],
			"end_date": [">=", from_date],
		},
		fields=["worker", "manpower_request", "start_date", "end_date"],
	)

	leaves = frappe.get_all(
		"Staff Leave",
		filters={
			"worker": ["in", worker_ids],
			"status": "Approved",
			"from_date": ["<=", to_date],
			"to_date": [">=", from_date],
		},
		fields=["worker", "from_date", "to_date"],
	)

	allocs_by_worker = {}
	for alloc in allocations:
		allocs_by_worker.setdefault(alloc.worker, []).append(alloc)

	leaves_by_worker = {}
	for leave in leaves:
		leaves_by_worker.setdefault(leave.worker, []).append(leave)

	rows = []
	for w in workers:
		w_allocs = allocs_by_worker.get(w.name, [])
		w_leaves = leaves_by_worker.get(w.name, [])

		assigned_projects = len({a.manpower_request for a in w_allocs if a.manpower_request})
		allocated_days = _count_covered_days(
			[(a.start_date, a.end_date) for a in w_allocs],
			from_date,
			to_date,
		)
		leave_days = _count_covered_days(
			[(l.from_date, l.to_date) for l in w_leaves],
			from_date,
			to_date,
		)
		utilization_pct = round(flt(allocated_days) / flt(total_days_in_range) * 100, 2)

		rows.append(
			{
				"worker": w.name,
				"worker_name": w.worker_name,
				"skill": w.role,
				"assigned_projects": assigned_projects,
				"allocated_days": allocated_days,
				"leave_days": leave_days,
				"utilization_pct": utilization_pct,
			}
		)

	return rows


def _count_covered_days(intervals, range_start, range_end) -> int:
	"""Count unique inclusive days covered by intervals clipped to [range_start, range_end]."""
	clipped = []
	for start, end in intervals:
		s = max(getdate(start), range_start)
		e = min(getdate(end), range_end)
		if s <= e:
			clipped.append((s, e))

	if not clipped:
		return 0

	clipped.sort(key=lambda pair: pair[0])
	merged = [clipped[0]]
	for start, end in clipped[1:]:
		prev_start, prev_end = merged[-1]
		if date_diff(start, prev_end) <= 1:
			merged[-1] = (prev_start, max(prev_end, end))
		else:
			merged.append((start, end))

	return sum(date_diff(end, start) + 1 for start, end in merged)


def get_chart(data: list[dict]) -> dict | None:
	if not data:
		return None

	return {
		"data": {
			"labels": [row["worker_name"] for row in data],
			"datasets": [
				{
					"name": _("Allocated Days"),
					"values": [row["allocated_days"] for row in data],
				},
				{
					"name": _("Leave Days"),
					"values": [row["leave_days"] for row in data],
				},
			],
		},
		"type": "bar",
		"colors": ["#2563eb", "#d97706"],
	}


def get_report_summary(data: list[dict]) -> list[dict]:
	total_workers = len(data)
	total_allocated_days = sum(row["allocated_days"] for row in data)
	total_leave_days = sum(row["leave_days"] for row in data)
	avg_utilization = (
		round(sum(row["utilization_pct"] for row in data) / total_workers, 2)
		if total_workers
		else 0
	)

	return [
		{
			"value": total_workers,
			"label": _("Total Workers"),
			"datatype": "Int",
			"indicator": "Blue",
		},
		{
			"value": total_allocated_days,
			"label": _("Total Allocated Days"),
			"datatype": "Int",
			"indicator": "Green",
		},
		{
			"value": total_leave_days,
			"label": _("Total Leave Days"),
			"datatype": "Int",
			"indicator": "Orange",
		},
		{
			"value": avg_utilization,
			"label": _("Avg Utilization %"),
			"datatype": "Percent",
			"indicator": "Blue",
		},
	]
