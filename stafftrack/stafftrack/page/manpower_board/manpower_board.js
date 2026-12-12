// Copyright (c) 2026, ismail and contributors
// For license information, please see license.txt

const ROLES = ["Electrician", "Plumber", "Technician", "Supervisor", "Developer", "Helper"];
const STATUS_FILTERS = ["All", "Open", "Partially Filled", "Fulfilled"];

frappe.pages["manpower-board"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Manpower Allocation Board"),
		single_column: true,
	});

	wrapper.board = new ManpowerBoard(page);
};

frappe.pages["manpower-board"].on_page_show = function (wrapper) {
	if (wrapper.board) {
		wrapper.board.refresh();
	}
};

class ManpowerBoard {
	constructor(page) {
		this.page = page;
		this.requests = [];
		this.active_filter = "All";
		this.selected_request = null;
		this.availability = null;
		this.unavailable_collapsed = false;

		this.$root = $('<div class="mpb-root"></div>').appendTo(this.page.body.addClass("no-border"));
		this.render_skeleton();
		this.bind_events();
		this.refresh();
	}

	render_skeleton() {
		this.$root.html(`
			<div class="mpb-toolbar">
				<div class="mpb-filters" data-role="filters"></div>
				<div class="mpb-actions">
					<button type="button" class="btn btn-default btn-sm" data-action="log-leave">
						${__("Log Leave")}
					</button>
					<button type="button" class="btn btn-primary btn-sm" data-action="new-request">
						+ ${__("New Request")}
					</button>
				</div>
			</div>
			<div class="mpb-layout">
				<div class="mpb-left-panel" data-role="requests-list"></div>
				<div class="mpb-right-panel" data-role="workspace"></div>
			</div>
		`);

		this.$filters = this.$root.find('[data-role="filters"]');
		this.$requests_list = this.$root.find('[data-role="requests-list"]');
		this.$workspace = this.$root.find('[data-role="workspace"]');
	}

	bind_events() {
		this.$root.on("click", '[data-action="filter"]', (e) => {
			const status = $(e.currentTarget).data("status");
			if (status && status !== this.active_filter) {
				this.active_filter = status;
				this.ensure_valid_selection();
				this.render_filters();
				this.render_requests();
				if (this.selected_request) {
					this.load_availability(this.selected_request);
				} else {
					this.availability = null;
					this.render_workspace();
				}
			}
		});

		this.$root.on("click", '[data-action="select-request"]', (e) => {
			const name = $(e.currentTarget).data("name");
			if (name && name !== this.selected_request) {
				this.selected_request = name;
				this.render_requests();
				this.load_availability(name);
			}
		});

		this.$root.on("click", '[data-action="new-request"]', () => this.open_new_request_modal());
		this.$root.on("click", '[data-action="log-leave"]', () => this.open_log_leave_modal());

		this.$root.on("click", '[data-action="assign-worker"]', (e) => {
			const $btn = $(e.currentTarget);
			const worker = $btn.data("worker");
			const worker_label = $btn.data("label");
			this.handle_assign($btn, worker, worker_label);
		});

		this.$root.on("click", '[data-action="remove-worker"]', (e) => {
			const $btn = $(e.currentTarget);
			const allocation = $btn.data("allocation");
			const worker_label = $btn.data("label");
			this.handle_unassign($btn, allocation, worker_label);
		});

		this.$root.on("click", '[data-action="toggle-unavailable"]', () => {
			this.unavailable_collapsed = !this.unavailable_collapsed;
			this.render_workspace();
		});
	}

	refresh(preferred_request = null) {
		return frappe
			.call({
				method: "stafftrack.api.get_board_data",
			})
			.then((r) => {
				this.requests = r.message || [];
				if (preferred_request) {
					this.selected_request = preferred_request;
				}
				this.ensure_valid_selection();
				this.render_filters();
				this.render_requests();

				if (this.selected_request) {
					return this.load_availability(this.selected_request);
				}
				this.availability = null;
				this.render_workspace();
			});
	}

	get_filtered_requests() {
		if (this.active_filter === "All") {
			return this.requests;
		}
		return this.requests.filter((req) => req.status === this.active_filter);
	}

	ensure_valid_selection() {
		const filtered = this.get_filtered_requests();
		if (!filtered.length) {
			this.selected_request = null;
			return;
		}
		const still_present = filtered.some((req) => req.name === this.selected_request);
		if (!still_present) {
			this.selected_request = filtered[0].name;
		}
	}

	load_availability(request_name) {
		return frappe
			.call({
				method: "stafftrack.api.get_worker_availability",
				args: { request_name },
			})
			.then((r) => {
				if (this.selected_request !== request_name) {
					return;
				}
				this.availability = r.message || null;
				this.render_workspace();
			});
	}

	render_filters() {
		const counts = { All: this.requests.length, Open: 0, "Partially Filled": 0, Fulfilled: 0 };
		this.requests.forEach((req) => {
			if (Object.prototype.hasOwnProperty.call(counts, req.status)) {
				counts[req.status] += 1;
			}
		});

		const html = STATUS_FILTERS.map((status) => {
			const active = this.active_filter === status ? "is-active" : "";
			return `
				<button type="button" class="mpb-filter-pill ${active}" data-action="filter" data-status="${escape_attr(status)}">
					<span>${escape_html(__(status))}</span>
					<span class="mpb-filter-count">${counts[status] || 0}</span>
				</button>
			`;
		}).join("");

		this.$filters.html(html);
	}

	render_requests() {
		const filtered = this.get_filtered_requests();
		if (!filtered.length) {
			this.$requests_list.html(`
				<div class="mpb-empty">
					${__("No manpower requests found for this filter.")}
				</div>
			`);
			return;
		}

		const cards = filtered
			.map((req) => {
				const selected = req.name === this.selected_request ? "is-selected" : "";
				const assigned = Number(req.assigned_count || 0);
				const required = Math.max(1, Number(req.headcount_required || 1));
				const pct = Math.min(100, Math.round((assigned / required) * 100));
				const status_cls = get_status_class(req.status);
				const fill_cls =
					req.status === "Fulfilled"
						? "is-fulfilled"
						: req.status === "Partially Filled"
							? "is-partial"
							: "";

				return `
					<div class="mpb-request-card ${selected}" data-action="select-request" data-name="${escape_attr(req.name)}">
						<div class="mpb-card-top">
							<h4 class="mpb-project-title">${escape_html(req.project_name)}</h4>
							<span class="mpb-status-badge ${status_cls}">${escape_html(__(req.status))}</span>
						</div>
						<div class="mpb-card-meta">
							<span class="mpb-role-badge">${escape_html(__(req.role_required))}</span>
							<span>${escape_html(format_date_range(req.start_date, req.end_date))}</span>
						</div>
						<div class="mpb-progress-row">
							<span>${__("{0} / {1} Assigned", [assigned, required])}</span>
							<span>${pct}%</span>
						</div>
						<div class="mpb-progress-track">
							<div class="mpb-progress-fill ${fill_cls}" style="width: ${pct}%;"></div>
						</div>
					</div>
				`;
			})
			.join("");

		this.$requests_list.html(cards);
	}

	render_workspace() {
		const req = this.requests.find((r) => r.name === this.selected_request);
		if (!req) {
			this.$workspace.html(`
				<div class="mpb-empty">
					${__("Select a manpower request on the left or create a new request to begin allocating workers.")}
				</div>
			`);
			return;
		}

		const assigned_workers = req.assigned_workers || [];
		const assigned_count = Number(req.assigned_count || assigned_workers.length);
		const required = Math.max(1, Number(req.headcount_required || 1));
		const remaining = Math.max(0, required - assigned_count);
		const is_fulfilled = req.status === "Fulfilled" || remaining === 0;
		const status_cls = get_status_class(req.status);

		const slots_text = is_fulfilled
			? __("Fulfilled ({0}/{1})", [assigned_count, required])
			: __("{0} {1} needed", [remaining, remaining === 1 ? __("slot") : __("slots")]);

		const available = this.availability ? this.availability.available || [] : [];
		const unavailable = this.availability ? this.availability.unavailable || [] : [];

		const assigned_html = assigned_workers.length
			? `<div class="mpb-worker-grid">
				${assigned_workers
					.map(
						(w) => `
						<div class="mpb-worker-card is-assigned">
							<div class="mpb-worker-info">
								<div class="mpb-worker-name">${escape_html(w.worker_name || w.worker)}</div>
								<div class="mpb-worker-meta">${escape_html(w.phone || w.role || "")}</div>
							</div>
							<button
								type="button"
								class="btn btn-default btn-xs mpb-btn-remove"
								data-action="remove-worker"
								data-allocation="${escape_attr(w.allocation_name)}"
								data-label="${escape_attr(w.worker_name || w.worker)}"
							>
								${__("Remove")}
							</button>
						</div>
					`
					)
					.join("")}
			</div>`
			: `<div class="mpb-empty">${__("No workers assigned yet.")}</div>`;

		const available_html = !this.availability
			? `<div class="mpb-empty">${__("Loading available workers...")}</div>`
			: available.length
				? `<div class="mpb-worker-grid">
					${available
						.map(
							(w) => `
							<div class="mpb-worker-card">
								<div class="mpb-worker-info">
									<div class="mpb-worker-name">${escape_html(w.worker_name || w.name)}</div>
									<div class="mpb-worker-meta">${escape_html(w.phone || w.role || "")}</div>
								</div>
								<button
									type="button"
									class="btn btn-primary btn-xs mpb-btn-assign"
									data-action="assign-worker"
									data-worker="${escape_attr(w.name)}"
									data-label="${escape_attr(w.worker_name || w.name)}"
									${is_fulfilled ? `disabled title="${escape_attr(__("Request is already Fulfilled"))}"` : ""}
								>
									${__("Assign")}
								</button>
							</div>
						`
						)
						.join("")}
				</div>`
				: `<div class="mpb-empty">${__("No free {0} workers available for these dates.", [escape_html(req.role_required)])}</div>`;

		const chevron = this.unavailable_collapsed ? "▸" : "▾";
		const unavailable_body = this.unavailable_collapsed
			? ""
			: unavailable.length
				? `<div class="mpb-worker-grid">
					${unavailable
						.map(
							(w) => `
							<div class="mpb-worker-card is-unavailable">
								<div class="mpb-worker-info">
									<div class="mpb-worker-name">${escape_html(w.worker_name || w.name)}</div>
									<div class="mpb-unavailable-reason">${escape_html(format_unavailable_reason(w.reason))}</div>
								</div>
							</div>
						`
						)
						.join("")}
				</div>`
				: `<div class="mpb-empty">${__("All active {0} workers are free.", [escape_html(req.role_required)])}</div>`;

		this.$workspace.html(`
			<div class="mpb-ws-header">
				<div>
					<h3 class="mpb-ws-title">${escape_html(req.project_name)}</h3>
					<div class="mpb-ws-sub">
						<span class="mpb-role-badge">${escape_html(__(req.role_required))}</span>
						<span class="mpb-status-badge ${status_cls}">${escape_html(__(req.status))}</span>
						<span>${escape_html(format_date_range(req.start_date, req.end_date))}</span>
					</div>
				</div>
				<div class="mpb-slots-pill ${is_fulfilled ? "is-fulfilled" : ""}">
					${escape_html(slots_text)}
				</div>
			</div>

			<div class="mpb-section">
				<div class="mpb-section-header">
					<h4 class="mpb-section-title">${__("Currently Assigned ({0})", [assigned_count])}</h4>
				</div>
				${assigned_html}
			</div>

			<div class="mpb-section">
				<div class="mpb-section-header">
					<h4 class="mpb-section-title">${__("Available {0}s ({1})", [escape_html(req.role_required), available.length])}</h4>
				</div>
				${available_html}
			</div>

			<div class="mpb-section mpb-unavailable-section">
				<div class="mpb-section-header">
					<button type="button" class="mpb-collapse-toggle" data-action="toggle-unavailable">
						<span>${chevron}</span>
						<span>${__("Unavailable Workers ({0})", [unavailable.length])}</span>
					</button>
				</div>
				${unavailable_body}
			</div>
		`);
	}

	handle_assign($btn, worker, worker_label) {
		if (!this.selected_request || !worker) return;
		$btn.prop("disabled", true);

		frappe
			.call({
				method: "stafftrack.api.assign_worker",
				args: {
					request_name: this.selected_request,
					worker_name: worker,
				},
			})
			.then(() => {
				frappe.show_alert({
					message: __("{0} assigned successfully.", [worker_label || worker]),
					indicator: "green",
				});
				return this.refresh(this.selected_request);
			})
			.catch(() => {
				$btn.prop("disabled", false);
			});
	}

	handle_unassign($btn, allocation_name, worker_label) {
		if (!allocation_name) return;
		$btn.prop("disabled", true);

		frappe
			.call({
				method: "stafftrack.api.unassign_worker",
				args: { allocation_name },
			})
			.then(() => {
				frappe.show_alert({
					message: __("{0} removed from request.", [worker_label || __("Worker")]),
					indicator: "orange",
				});
				return this.refresh(this.selected_request);
			})
			.catch(() => {
				$btn.prop("disabled", false);
			});
	}

	open_new_request_modal() {
		const today = frappe.datetime.get_today();
		const dialog = new frappe.ui.Dialog({
			title: __("New Manpower Request"),
			fields: [
				{
					fieldname: "project_name",
					fieldtype: "Data",
					label: __("Project Name"),
					reqd: 1,
				},
				{
					fieldname: "role_required",
					fieldtype: "Select",
					label: __("Role Required"),
					options: ROLES.join("\n"),
					reqd: 1,
				},
				{
					fieldname: "headcount_required",
					fieldtype: "Int",
					label: __("Headcount Required"),
					default: 1,
					reqd: 1,
				},
				{
					fieldtype: "Column Break",
				},
				{
					fieldname: "start_date",
					fieldtype: "Date",
					label: __("Start Date"),
					default: today,
					reqd: 1,
				},
				{
					fieldname: "end_date",
					fieldtype: "Date",
					label: __("End Date"),
					default: frappe.datetime.add_days(today, 4),
					reqd: 1,
				},
			],
			primary_action_label: __("Create Request"),
			primary_action: (values) => {
				dialog.disable_primary_action();
				frappe
					.call({
						method: "frappe.client.insert",
						args: {
							doc: {
								doctype: "Manpower Request",
								...values,
							},
						},
					})
					.then((r) => {
						const created = r.message;
						dialog.hide();
						frappe.show_alert({
							message: __("Created request for {0}.", [created.project_name]),
							indicator: "green",
						});
						if (this.active_filter !== "All" && this.active_filter !== "Open") {
							this.active_filter = "All";
						}
						return this.refresh(created.name);
					})
					.catch(() => {
						dialog.enable_primary_action();
					});
			},
		});

		dialog.show();
	}

	open_log_leave_modal() {
		const today = frappe.datetime.get_today();
		const dialog = new frappe.ui.Dialog({
			title: __("Log Staff Leave"),
			fields: [
				{
					fieldname: "worker",
					fieldtype: "Link",
					label: __("Worker"),
					options: "Staff Worker",
					reqd: 1,
					get_query: () => ({ filters: { status: "Active" } }),
				},
				{
					fieldname: "from_date",
					fieldtype: "Date",
					label: __("From Date"),
					default: today,
					reqd: 1,
				},
				{
					fieldname: "to_date",
					fieldtype: "Date",
					label: __("To Date"),
					default: today,
					reqd: 1,
				},
				{
					fieldname: "reason",
					fieldtype: "Small Text",
					label: __("Reason"),
				},
			],
			primary_action_label: __("Save Leave"),
			primary_action: (values) => {
				dialog.disable_primary_action();
				frappe
					.call({
						method: "stafftrack.api.quick_create_leave",
						args: values,
					})
					.then(() => {
						dialog.hide();
						frappe.show_alert({
							message: __("Approved leave logged."),
							indicator: "green",
						});
						return this.refresh(this.selected_request);
					})
					.catch(() => {
						dialog.enable_primary_action();
					});
			},
		});

		dialog.show();
	}
}

function get_status_class(status) {
	if (status === "Fulfilled") return "mpb-status-fulfilled";
	if (status === "Partially Filled") return "mpb-status-partial";
	return "mpb-status-open";
}

function format_short_date(date_str, include_year = false) {
	if (!date_str) return "";
	const dt = frappe.datetime.str_to_obj(date_str);
	if (!dt || Number.isNaN(dt.getTime())) return date_str;
	const opts = { month: "short", day: "numeric" };
	if (include_year) opts.year = "numeric";
	return dt.toLocaleDateString("en-US", opts);
}

function format_date_range(start_str, end_str) {
	if (!start_str || !end_str) return start_str || end_str || "";
	const start_year = String(start_str).slice(0, 4);
	const end_year = String(end_str).slice(0, 4);
	if (start_year === end_year) {
		return `${format_short_date(start_str, false)} – ${format_short_date(end_str, true)}`;
	}
	return `${format_short_date(start_str, true)} – ${format_short_date(end_str, true)}`;
}

function format_unavailable_reason(reason) {
	if (!reason) return __("Unavailable");
	const match = String(reason).match(/^On Leave \((\d{4}-\d{2}-\d{2}) to (\d{4}-\d{2}-\d{2})\)$/);
	if (match) {
		return __("On Leave: {0} – {1}", [
			format_short_date(match[1], false),
			format_short_date(match[2], false),
		]);
	}
	return reason;
}

function escape_html(value) {
	return frappe.utils.escape_html(value == null ? "" : String(value));
}

function escape_attr(value) {
	return escape_html(value).replace(/"/g, "&quot;");
}
