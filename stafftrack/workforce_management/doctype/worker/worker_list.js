frappe.listview_settings["Worker"] = {
	add_fields: ["is_active", "hourly_rate"],
	get_indicator(doc) {
		if (doc.is_active) {
			return [__("Active"), "green", "is_active,=,1"];
		} else {
			return [__("Inactive"), "red", "is_active,=,0"];
		}
	}
};
