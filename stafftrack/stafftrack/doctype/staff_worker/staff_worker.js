// Copyright (c) 2026, ismail and contributors
// For license information, please see license.txt

frappe.ui.form.on("Staff Worker", {
	refresh(frm) {
		if (!frm.is_new()) {
			frm.add_custom_button(__("View Allocations"), () => {
				frappe.set_route("List", "Staff Allocation", { worker: frm.doc.name });
			});
			frm.add_custom_button(__("View Leaves"), () => {
				frappe.set_route("List", "Staff Leave", { worker: frm.doc.name });
			});
		}
	},
});
