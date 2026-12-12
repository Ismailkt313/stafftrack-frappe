frappe.listview_settings["Work Order"] = {
	add_fields: ["status", "budget", "total_allocated_labour_cost"],
	get_indicator(doc) {
		const colors = {
			"Draft": "gray",
			"Open": "orange",
			"In Progress": "blue",
			"Completed": "green",
			"Cancelled": "red"
		};
		return [__(doc.status || "Draft"), colors[doc.status] || "gray", "status,=," + doc.status];
	}
};
