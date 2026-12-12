frappe.listview_settings["client"] = {
	add_fields: ["is_active", "location"],
	get_indicator(doc) {
		if (doc.is_active) {
			return [__("Active"), "green", "is_active,=,1"];
		} else {
			return [__("Inactive"), "red", "is_active,=,0"];
		}
	}
};
