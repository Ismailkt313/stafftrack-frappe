// Copyright (c) 2026, ismail and contributors
// For license information, please see license.txt

frappe.ui.form.on("Staff Leave", {
	setup(frm) {
		frm.set_query("worker", () => ({
			filters: { status: "Active" },
		}));
	},
});
