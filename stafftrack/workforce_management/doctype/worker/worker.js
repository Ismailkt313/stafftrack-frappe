// Copyright (c) 2026, ismail and contributors
// For license information, please see license.txt

frappe.ui.form.on("Worker", {
	refresh(frm) {
		if (!frm.is_new()) {
			frm.add_custom_button(__("Allocations"), function() {
				frappe.set_route("List", "Manpower Allocation", { worker: frm.doc.name });
			}, __("View"));
		}
	},
	hourly_rate(frm) {
		if (frm.doc.hourly_rate < 0) {
			frappe.msgprint(__("Hourly Rate cannot be negative."));
			frm.set_value("hourly_rate", 0);
		}
	}
});
