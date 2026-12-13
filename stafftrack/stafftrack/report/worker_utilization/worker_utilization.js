// Copyright (c) 2026, ismail and contributors
// For license information, please see license.txt

frappe.query_reports["Worker Utilization"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.month_start(),
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.month_end(),
			reqd: 1,
		},
		{
			fieldname: "skill",
			label: __("Skill"),
			fieldtype: "Select",
			options: [
				"",
				"Electrician",
				"Plumber",
				"Technician",
				"Supervisor",
				"Developer",
				"Helper",
			].join("\n"),
		},
	],

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "worker" && data && data.worker_name) {
			const slug = frappe.router.slug("Staff Worker");
			const href = `/app/${slug}/${encodeURIComponent(data.worker)}`;
			return `<a href="${href}">${frappe.utils.escape_html(data.worker_name)}</a>`;
		}
		return value;
	},
};
