frappe.listview_settings["Manpower Allocation"] = {
	add_fields: ["start_date", "end_date", "total_labour_cost"],
	get_indicator(doc) {
		const today = frappe.datetime.get_today();
		if (doc.end_date && doc.end_date < today) {
			return [__("Completed"), "gray", "end_date,<," + today];
		} else if (doc.start_date && doc.start_date > today) {
			return [__("Upcoming"), "blue", "start_date,>," + today];
		} else {
			return [__("Active"), "green", "start_date,<=," + today];
		}
	}
};
