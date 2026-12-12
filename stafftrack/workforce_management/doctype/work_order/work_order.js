// Copyright (c) 2026, ismail and contributors
// For license information, please see license.txt

frappe.ui.form.on("Work Order", {
	refresh(frm) {
		if (!frm.is_new()) {
			frm.add_custom_button(__("Allocate Worker"), function() {
				frappe.new_doc("Manpower Allocation", {
					work_order: frm.doc.name,
					start_date: frm.doc.start_date,
					end_date: frm.doc.end_date
				});
			}, __("Actions"));

			frm.add_custom_button(__("View Allocations"), function() {
				frappe.set_route("List", "Manpower Allocation", { work_order: frm.doc.name });
			}, __("View"));

			if (frm.doc.budget && frm.doc.budget > 0) {
				const allocated = frm.doc.total_allocated_labour_cost || 0;
				if (allocated > frm.doc.budget) {
					frm.dashboard.set_headline_alert(
						__("Total Allocated Labour Cost ({0}) exceeds Budget ({1})!", [
							format_currency(allocated),
							format_currency(frm.doc.budget)
						]),
						"red"
					);
				} else {
					const remaining = frm.doc.budget - allocated;
					frm.dashboard.set_headline_alert(
						__("Budget: {0} | Allocated: {1} | Remaining: {2}", [
							format_currency(frm.doc.budget),
							format_currency(allocated),
							format_currency(remaining)
						]),
						"green"
					);
				}
			}
		}
	},
	client(frm) {
		if (frm.doc.client && !frm.doc.location) {
			frappe.db.get_value("client", frm.doc.client, "location")
				.then(r => {
					if (r && r.message && r.message.location) {
						frm.set_value("location", r.message.location);
					}
				});
		}
	},
	start_date(frm) {
		validate_dates(frm);
	},
	end_date(frm) {
		validate_dates(frm);
	},
	budget(frm) {
		if (frm.doc.budget < 0) {
			frappe.msgprint(__("Budget cannot be negative."));
			frm.set_value("budget", 0);
		}
	}
});

function validate_dates(frm) {
	if (frm.doc.start_date && frm.doc.end_date) {
		if (frm.doc.end_date < frm.doc.start_date) {
			frappe.msgprint(__("End Date cannot be before Start Date."));
			frm.set_value("end_date", "");
		}
	}
}
