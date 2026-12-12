// Copyright (c) 2026, ismail and contributors
// For license information, please see license.txt

frappe.ui.form.on("client", {
	refresh(frm) {
		if (!frm.is_new()) {
			frm.add_custom_button(__("Work Orders"), function() {
				frappe.set_route("List", "Work Order", { client: frm.doc.name });
			}, __("View"));
		}
	}
});
