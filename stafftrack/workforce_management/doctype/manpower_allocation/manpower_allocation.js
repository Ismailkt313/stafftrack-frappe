// Copyright (c) 2026, ismail and contributors
// For license information, please see license.txt

frappe.ui.form.on("Manpower Allocation", {
	setup(frm) {
		frm.set_query("worker", function() {
			return {
				filters: {
					is_active: 1
				}
			};
		});

		frm.set_query("work_order", function() {
			return {
				filters: {
					status: ["in", ["Draft", "Open", "In Progress"]]
				}
			};
		});
	},

	refresh(frm) {
		calculate_allocation(frm);
	},

	worker(frm) {
		if (frm.doc.worker) {
			frappe.db.get_value("Worker", frm.doc.worker, ["hourly_rate", "is_active"])
				.then(r => {
					if (r && r.message) {
						if (r.message.is_active === 0) {
							frappe.msgprint(__("Selected Worker is inactive. Please choose an active worker."));
						}
						if (r.message.hourly_rate != null) {
							frm.set_value("hourly_rate", r.message.hourly_rate);
						}
					}
				});
		}
	},

	start_date(frm) {
		calculate_allocation(frm);
	},

	end_date(frm) {
		calculate_allocation(frm);
	},

	hours_per_day(frm) {
		if (frm.doc.hours_per_day < 0) {
			frappe.msgprint(__("Hours Per Day cannot be negative."));
			frm.set_value("hours_per_day", 0);
		} else if (frm.doc.hours_per_day > 24) {
			frappe.msgprint(__("Hours Per Day cannot exceed 24 hours."));
			frm.set_value("hours_per_day", 24);
		}
		calculate_allocation(frm);
	},

	hourly_rate(frm) {
		if (frm.doc.hourly_rate < 0) {
			frappe.msgprint(__("Hourly Rate cannot be negative."));
			frm.set_value("hourly_rate", 0);
		}
		calculate_allocation(frm);
	}
});

function calculate_allocation(frm) {
	const { start_date, end_date } = frm.doc;
	const hours_per_day = flt(frm.doc.hours_per_day);
	const hourly_rate = flt(frm.doc.hourly_rate);

	if (!start_date || !end_date) {
		frm.set_value("working_days", 0);
		frm.set_value("total_hours", 0);
		frm.set_value("total_labour_cost", 0);
		frm.set_value("total_labor_cost", 0);
		return;
	}

	if (end_date < start_date) {
		frappe.msgprint(__("End Date cannot be before Start Date."));
		frm.set_value("working_days", 0);
		frm.set_value("total_hours", 0);
		frm.set_value("total_labour_cost", 0);
		frm.set_value("total_labor_cost", 0);
		return;
	}

	const start = frappe.datetime.str_to_obj(start_date);
	const end = frappe.datetime.str_to_obj(end_date);
	const working_days = Math.round((end - start) / 86400000) + 1;
	const total_hours = working_days * hours_per_day;
	const total_cost = total_hours * hourly_rate;

	frm.set_value("working_days", Math.max(0, working_days));
	frm.set_value("total_hours", Math.max(0, total_hours));
	frm.set_value("total_labour_cost", Math.max(0, total_cost));
	frm.set_value("total_labor_cost", Math.max(0, total_cost));
}
