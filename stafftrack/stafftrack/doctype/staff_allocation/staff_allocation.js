// Copyright (c) 2026, ismail and contributors
// For license information, please see license.txt

frappe.ui.form.on("Staff Allocation", {
	setup(frm) {
		frm.set_query("worker", () => ({
			filters: { status: "Active" },
		}));
	},

	manpower_request(frm) {
		if (frm.doc.manpower_request) {
			frappe.db
				.get_value("Manpower Request", frm.doc.manpower_request, ["start_date", "end_date"])
				.then((r) => {
					if (r && r.message) {
						if (!frm.doc.start_date && r.message.start_date) {
							frm.set_value("start_date", r.message.start_date);
						}
						if (!frm.doc.end_date && r.message.end_date) {
							frm.set_value("end_date", r.message.end_date);
						}
					}
				});
		}
	},
});
