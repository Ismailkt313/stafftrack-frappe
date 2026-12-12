// Copyright (c) 2026, ismail and contributors
// For license information, please see license.txt

frappe.ui.form.on("Manpower Request", {
	refresh(frm) {
		if (!frm.is_new()) {
			frm.add_custom_button(__("View Allocations"), () => {
				frappe.set_route("List", "Staff Allocation", { manpower_request: frm.doc.name });
			});
		}
	},
});
