// Copyright (c) 2026, ismail and contributors
// For license information, please see license.txt

frappe.query_reports["Manpower and Labour Cost by Work Order"] = {
	filters: [
		{
			fieldname: "work_order",
			label: __("Work Order"),
			fieldtype: "Link",
			options: "Work Order"
		},
		{
			fieldname: "client",
			label: __("Client"),
			fieldtype: "Link",
			options: "client"
		},
		{
			fieldname: "status",
			label: __("Status"),
			fieldtype: "Select",
			options: "\nDraft\nOpen\nIn Progress\nCompleted\nCancelled"
		},
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date"
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date"
		}
	]
};
