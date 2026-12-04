/**
 * The backlog dashboard's page script (dashboard.ts inlines it, allowed by its hash in the page's CSP). It reads the
 * data dashboard.ts embedded as JSON and builds the page from it. Every string from the data is inserted as text
 * (`append` of a string, `textContent`), never parsed as HTML, and a link's href is only ever a URL that starts with
 * `https://` ({@link safeUrl}), so nothing in an issue title or a question can add markup or script. Read-only: the
 * filters only hide rows, and nothing is sent anywhere. The open tab is kept in the URL's hash so a reload keeps it.
 */
(() =>
{
	"use strict";

	const data = JSON.parse(document.getElementById("dashboard-data").textContent);
	const app = document.getElementById("app");

	/** `url` when it is an https URL, else null: the only hrefs the page sets. */
	const safeUrl = (url) => (typeof url === "string" && url.startsWith("https://") ? url : null);

	/**
	 * An element: `props` sets its class, `on<event>` listeners and plain attributes (names are always this script's
	 * own, never the data's); children are nodes or strings, a string always becoming a text node.
	 */
	function h(tag, props, ...children)
	{
		const node = document.createElement(tag);
		for (const [key, value] of Object.entries(props ?? {}))
		{
			if (value === undefined || value === null || value === false)
			{
				continue;
			}
			if (key === "class")
			{
				node.className = value;
			}
			else if (key.startsWith("on"))
			{
				node.addEventListener(key.slice(2), value);
			}
			else
			{
				node.setAttribute(key, value === true ? "" : String(value));
			}
		}
		for (const child of children.flat(Infinity))
		{
			if (child !== undefined && child !== null && child !== false)
			{
				node.append(child);
			}
		}
		return node;
	}

	/** A link to `url` when it is safe, else the text alone. */
	function link(url, text, props)
	{
		const href = safeUrl(url);
		return href === null ? h("span", props, text) : h("a", {
			...props,
			href,
			rel: "noopener noreferrer",
			target: "_blank",
		}, text);
	}

	/** A local time for an ISO time, in a <time> element carrying the ISO time. */
	function time(iso)
	{
		if (!iso)
		{
			return "—";
		}
		const d = new Date(iso);
		const text = Number.isNaN(d.getTime()) ? iso : d.toLocaleString(undefined, {
			dateStyle: "medium",
			timeStyle: "short",
		});
		return h("time", {
			datetime: iso,
			title: iso,
		}, text);
	}

	const statusClass = (status) => `s-${["todo", "doing", "blocked", "done", "superseded"].includes(status) ? status : "unknown"}`;

	/** A status chip: the word itself, so a screen reader reads it as written. */
	const statusChip = (status) => h("span", {
		class: `chip ${statusClass(status)}`,
	}, status ?? "unknown");

	const kindBadge = (kind) => h("span", {
		class: `badge k-${kind}`,
	}, kind);

	/**
	 * Inline Markdown as nodes: `code`, **bold**, [text](https://…) and bare https URLs; everything else stays text.
	 * The data is never parsed as HTML.
	 */
	function inline(text)
	{
		const out = [];
		const pattern = /`([^`]+)`|\*\*([^*]+)\*\*|\[([^\]]+)\]\(([^)\s]+)\)|(https:\/\/[^\s<>()]+[^\s<>().,;:!?'"])/g;
		let last = 0;
		for (const m of text.matchAll(pattern))
		{
			out.push(text.slice(last, m.index));
			if (m[1] !== undefined)
			{
				out.push(h("code", null, m[1]));
			}
			else if (m[2] !== undefined)
			{
				out.push(h("strong", null, inline(m[2])));
			}
			else if (m[3] !== undefined)
			{
				out.push(link(m[4], m[3]));
			}
			else
			{
				out.push(link(m[5], m[5]));
			}
			last = m.index + m[0].length;
		}
		out.push(text.slice(last));
		return out;
	}

	/** A Markdown section as simple blocks: headings, bullet lists, fenced code and paragraphs (line breaks kept). */
	function markdown(text)
	{
		const root = h("div", {
			class: "md",
		});
		const lines = text.split("\n");
		let para = [];
		let list = null;
		const flush = () =>
		{
			if (para.length > 0)
			{
				root.append(h("p", null, inline(para.join("\n"))));
				para = [];
			}
			list = null;
		};
		for (let i = 0; i < lines.length; i++)
		{
			const line = lines[i];
			if (line.trim().startsWith("```"))
			{
				flush();
				const body = [];
				for (i++; i < lines.length && !lines[i].trim().startsWith("```"); i++)
				{
					body.push(lines[i]);
				}
				root.append(h("pre", null, h("code", null, body.join("\n"))));
				continue;
			}
			const heading = /^#{1,6}\s+(.*)$/.exec(line);
			const bullet = /^\s*[-*]\s+(.*)$/.exec(line);
			if (heading)
			{
				flush();
				root.append(h("h4", null, inline(heading[1])));
			}
			else if (bullet)
			{
				if (para.length > 0)
				{
					flush();
				}
				if (list === null)
				{
					list = h("ul");
					root.append(list);
				}
				list.append(h("li", null, inline(bullet[1])));
			}
			else if (line.trim() === "")
			{
				flush();
			}
			else
			{
				list = null;
				para.push(line);
			}
		}
		flush();
		return root;
	}

	// ---- Order tab: highlight state and filters --------------------------------------------------------------------

	const rows = new Map();
	const byId = new Map(data.open.map((r) => [r.id, r]));
	let focused = null;
	/** Shows every row again (orderPanel sets it); true when a filter was on. */
	let clearFilters = () => false;
	const focusBar = h("div", {
		class: "focusbar",
		role: "status",
		hidden: true,
	});

	/**
	 * Highlights `id`'s row, the open items it depends on and those that depend on it. A row's own # button toggles
	 * (`toggle`); a dependency chip always focuses its target, and when the filters hide that row they are cleared and
	 * the bar says so.
	 */
	function focus(id, scroll, toggle)
	{
		focused = toggle && focused === id ? null : id;
		const cleared = focused !== null && rows.get(focused)?.hidden === true && clearFilters();
		const row = focused === null ? null : byId.get(focused);
		// Only open items have rows: a done dependency is shown by its chip, not highlighted.
		const deps = new Set(row ? [...row.dependsOn, ...row.design].map((d) => d.id).filter((d) => byId.has(d)) : []);
		const dependents = new Set(row ? row.dependents : []);
		for (const [rid, tr] of rows)
		{
			tr.classList.toggle("focus", rid === focused);
			tr.classList.toggle("is-dep", deps.has(rid));
			tr.classList.toggle("is-dependent", dependents.has(rid));
			tr.querySelector(".pos button").setAttribute("aria-pressed", String(rid === focused));
		}
		focusBar.replaceChildren();
		focusBar.hidden = row === null;
		if (row)
		{
			focusBar.append(
				h("span", null, h("strong", null, row.id), ": ", h("span", {
					class: "chip s-done",
				}, `${deps.size} open it depends on`), " ", h("span", {
					class: "chip s-unknown",
				}, `${dependents.size} depending on it`)),
				cleared ? h("span", null, "Filters cleared to show it.") : null,
				h("button", {
					type: "button",
					onclick: () => focus(row.id, false, true),
				}, "Clear"),
			);
			if (scroll)
			{
				rows.get(row.id)?.scrollIntoView({
					block: "center",
					behavior: "smooth",
				});
			}
		}
	}

	/** A dependency or design chip: a button that highlights an open item, else a link to its issue. */
	function idChip(d)
	{
		const cls = `chip ${statusClass(d.status)}`;
		const label = `${d.id}, ${d.status ?? "unknown"}`;
		if (byId.has(d.id))
		{
			return h("button", {
				type: "button",
				class: cls,
				"aria-label": `${label}: highlight it`,
				title: label,
				onclick: () => focus(d.id, true, false),
			}, d.id);
		}
		return link(d.url, d.id, {
			class: cls,
			"aria-label": label,
			title: label,
		});
	}

	const chips = (list) => (list.length === 0 ? h("span", {
		class: "waiting",
	}, "—") : h("div", {
		class: "chips",
	}, list.map(idChip)));

	/**
	 * Ready (dependencies done), in progress, or what it waits for. "Ready" is dashboard.ts readiness's, not run-backlog's
	 * "eligible", which also counts a dependency in flight in its run.
	 */
	function readiness(r)
	{
		if (r.ready)
		{
			return h("span", {
				class: "is-ready",
			}, "✓ Ready (dependencies done)");
		}
		return h("span", {
			class: "waiting",
		}, r.status === "doing" ? "In progress" : `Waits for ${r.waitingOn.join("; ")}`);
	}

	function orderRow(r)
	{
		const sub = [r.group ? `group ${r.group}` : null, r.milestone, r.areas.length > 0 ? r.areas.join(", ") : null].filter(Boolean);
		const tr = h(
			"tr",
			{
				id: `row-${r.id}`,
			},
			h("td", {
				class: "pos num",
				"data-label": "Position",
			}, h("button", {
				type: "button",
				"aria-pressed": "false",
				"aria-label": `Position ${r.position}: highlight what ${r.id} depends on and what depends on it`,
				onclick: () => focus(r.id, false, true),
			}, `#${r.position}`)),
			h("td", {
				class: "pri num",
				"data-label": "Priority",
			}, r.priority === null ? "— (not accepted)" : String(r.priority)),
			h(
				"td",
				null,
				link(r.url, r.id, {
					class: "idlink",
					"aria-label": `${r.id}, open its issue`,
				}),
				" ",
				kindBadge(r.kind),
				" ",
				h("span", {
					class: "title",
				}, r.title),
				sub.length > 0 ? h("div", {
					class: "sub",
				}, sub.map((s) => h("span", null, s))) : null,
			),
			h("td", {
				"data-label": "Status",
			}, statusChip(r.status)),
			h("td", {
				"data-label": "Depends on",
			}, chips(r.dependsOn)),
			h("td", {
				"data-label": "Design",
			}, chips(r.design)),
			h("td", {
				"data-label": "Ready",
			}, readiness(r)),
		);
		rows.set(r.id, tr);
		return tr;
	}

	function orderPanel()
	{
		const search = h("input", {
			type: "search",
			placeholder: "Search ID, title, group, milestone, area",
			"aria-label": "Search open items",
		});
		const kind = h("select", {
			"aria-label": "Kind",
		}, h("option", {
			value: "",
		}, "Stories and bugs"), h("option", {
			value: "story",
		}, "Stories"), h("option", {
			value: "bug",
		}, "Bugs"));
		const status = h("select", {
			"aria-label": "Status",
		}, h("option", {
			value: "",
		}, "Any status"), ["doing", "todo", "blocked"].map((s) => h("option", {
			value: s,
		}, s)));
		const ready = h("input", {
			type: "checkbox",
		});
		const shown = h("span", {
			class: "meta",
			"aria-live": "polite",
		});
		const tbody = h("tbody", null, data.open.map(orderRow));
		const apply = () =>
		{
			const q = search.value.trim().toLowerCase();
			let n = 0;
			for (const r of data.open)
			{
				const text = [r.id, r.title, r.group ?? "", r.milestone ?? "", ...r.areas].join(" ").toLowerCase();
				const show = (q === "" || text.includes(q)) && (kind.value === "" || r.kind === kind.value)
					&& (status.value === "" || r.status === status.value) && (!ready.checked || r.ready);
				rows.get(r.id).hidden = !show;
				n += show ? 1 : 0;
			}
			shown.textContent = `Showing ${n} of ${data.open.length}`;
		};
		for (const input of [search, kind, status, ready])
		{
			input.addEventListener("input", apply);
		}
		clearFilters = () =>
		{
			const on = search.value !== "" || kind.value !== "" || status.value !== "" || ready.checked;
			search.value = "";
			kind.value = "";
			status.value = "";
			ready.checked = false;
			apply();
			return on;
		};
		apply();
		return [
			data.problems.length > 0 ? h(
				"div",
				{
					class: "card problems",
				},
				h("h2", null, `Skipped issues (${data.problems.length})`),
				h("ul", null, data.problems.map((p) => h("li", null, link(p.url, `#${p.issue}`), p.id ? ` (${p.id})` : "", `: ${p.message}`))),
			) : null,
			h("div", {
				class: "filters",
			}, search, kind, status, h("label", null, ready, "Ready (dependencies done) only"), shown),
			h("p", {
				class: "hint",
			}, "In priority order (doing, then todo, then blocked). Ready means every dependency and design story is done; a run may also start an item whose "
				+ "dependency it is building. Press a row's # to highlight what it depends on (green) and what depends on it (amber)."),
			focusBar,
			data.open.length === 0 ? h("p", {
				class: "empty",
			}, "Nothing is open.") : h("div", {
				class: "scroller",
			}, h(
				"table",
				{
					class: "order",
				},
				h("thead", null, h("tr", null, ["#", "Priority", "Item", "Status", "Depends on", "Design", "Ready"].map((t) => h("th", {
					scope: "col",
				}, t)))),
				tbody,
			)),
		];
	}

	// ---- Run tab ---------------------------------------------------------------------------------------------------

	/** The run journal's item events in words (claims.ts RUN_ITEM_KINDS); an unknown kind shows as written. */
	const EVENT_WORDS = {
		"item-start": "started",
		"needs-lead": "waiting for the lead",
		park: "parked for the owner",
		resume: "resumed",
		held: "set aside",
		"pr-open": "pull request opened",
		ready: "ready to merge",
		merged: "merged",
		conflict: "merge conflict",
		duplicate: "found to be a duplicate",
		"turn-cap": "hit its turn limit",
		findings: "pre-PR review findings logged",
	};
	const eventWords = (kind) => (Object.hasOwn(EVENT_WORDS, kind) ? EVENT_WORDS[kind] : kind);

	/** The two reviews the run's tracker scores, by name. */
	const REVIEW_WORDS = {
		backlog: "Backlog review",
		parity: "Doc parity review",
	};

	function runCard(run, heading)
	{
		const p = run.progress;
		return h(
			"div",
			{
				class: "card",
			},
			h("h2", null, `${heading} ${run.id}`),
			h(
				"p",
				{
					class: "kv",
				},
				h("span", null, "Items ", h("b", null, String(run.n))),
				h("span", null, "Concurrency ", h("b", null, String(run.c)), " (items built at once)"),
				h("span", null, "Started ", h("b", null, time(run.startedAt))),
				h("span", null, "Last event ", h("b", null, time(run.lastEventAt))),
				h("span", null, "New-story hold ", h("b", null, run.newStoryHold ? "on" : "off"), run.newStoryHold ? " (a review is due or running; bugs may still start)" : null),
				run.interrupted ? h("span", null, h("b", null, "Interrupted")) : null,
				run.abandoned ? h("span", null, h("b", null, "Abandoned")) : null,
			),
			h("p", {
				class: "kv",
			}, h("span", null, h("b", null, `${p.finished.length} of ${p.total} merged (${p.percent}%)`)), h("span", null, `${p.inFlight.length} in flight`), h("span", null, `${p.parked.length} parked`), h("span", null, `${p.setAside.length} set aside`), h("span", null, `${p.next.length} not started`)),
			h("progress", {
				max: String(Math.max(p.total, 1)),
				value: String(p.finished.length),
				"aria-label": `${p.finished.length} of ${p.total} merged`,
			}),
			run.items.length === 0 ? h("p", {
				class: "empty",
			}, "No items yet.") : h("div", {
				class: "scroller",
			}, h(
				"table",
				null,
				h("thead", null, h("tr", null, ["Item", "State", "Latest event", "Pull request"].map((t) => h("th", {
					scope: "col",
				}, t)))),
				h("tbody", null, run.items.map((i) => h(
					"tr",
					null,
					h("td", null, link(i.issueUrl, i.id, {
						class: "idlink",
					})),
					h("td", null, i.state),
					h("td", null, i.latest ? [eventWords(i.latest.kind), " ", h("span", {
						class: "meta",
					}, time(i.latest.at))] : "—"),
					h("td", null, i.pr === null ? "—" : link(i.prUrl, `#${i.pr}`)),
				))),
			)),
			h("h3", null, "Reviews in this run"),
			h("p", {
				class: "note",
			}, "The run's tracker scores how needed each review is; a score at its threshold, or the stories-merged count at its ceiling, makes it due. "
				+ "A rule, ADR or check change also makes it due, which this page doesn't check."),
			h("ul", null, run.reviews.map((r) => h(
				"li",
				null,
				h("b", null, REVIEW_WORDS[r.review] ?? r.review),
				r.score === null ? ": not scored since it last ran" : [`: score ${r.score} of 10 against threshold ${r.threshold} (`, time(r.at), ")"],
				` · ${r.merged.length} of ${r.ceiling} stories merged since it last ran${r.merged.length > 0 ? ` (${r.merged.join(", ")})` : ""}`,
				r.reason ? h("div", {
					class: "sub",
				}, r.reason) : null,
			))),
		);
	}

	function runPanel()
	{
		const claims = data.claims.length === 0 ? h("p", {
			class: "empty",
		}, "No claims in flight.") : h("ul", null, data.claims.map((c) => h(
			"li",
			null,
			link(c.url, c.id, {
				class: "idlink",
			}),
			" · claimed ",
			time(c.claimedAt),
			` · ${c.files} file${c.files === 1 ? "" : "s"}`,
			c.barrier ? " · barrier (runs alone: nothing else starts while it is in flight)" : "",
			c.mergeAfter.length > 0 ? ` · merges after ${c.mergeAfter.join(", ")}` : "",
		)));
		return [
			data.runError ? h("div", {
				class: "card problems",
			}, h("h2", null, "Run state unreadable"), h("p", null, data.runError)) : null,
			data.run ? runCard(data.run, "Run") : h("div", {
				class: "card",
			}, h("h2", null, "No run in progress")),
			h("div", {
				class: "card",
			}, h("h2", null, "Claims in flight"), claims),
			data.lastRun ? runCard(data.lastRun, "Last run") : null,
		];
	}

	// ---- Needs you tab ---------------------------------------------------------------------------------------------

	function needsPanel()
	{
		const blocked = data.blockedWithoutQuestion;
		return [
			data.questions.length === 0 ? h("div", {
				class: "card",
			}, h("p", {
				class: "empty",
			}, "No open questions.")) : data.questions.map((q) => h(
				"div",
				{
					class: "card",
				},
				h("h3", null, q.heading),
				h("p", {
					class: "kv",
				}, h("span", null, `Blocks ${q.blocks.length}`), q.blocks.length > 0 ? h("span", {
					class: "chips",
				}, q.blocks.map(idChip)) : null),
				q.options.length > 0 ? [h("b", null, "Options"), h("ul", {
					class: "options md",
				}, q.options.map((o) => h("li", null, inline(o))))] : null,
				h("details", null, h("summary", null, "Full question"), markdown(q.text)),
			)),
			h(
				"div",
				{
					class: "card",
				},
				h("h2", null, "Blocked with no question"),
				blocked.length === 0 ? h("p", {
					class: "empty",
				}, "None: every blocked item has a question.") : h("div", {
					class: "chips",
				}, blocked.map(idChip)),
			),
		];
	}

	// ---- Done tab --------------------------------------------------------------------------------------------------

	function closedGroup(label, list)
	{
		return h("details", {
			class: "card",
		}, h("summary", null, `${label} (${list.length})`), list.length === 0 ? h("p", {
			class: "empty",
		}, "None.") : h("ul", {
			class: "idlist",
		}, list.map((r) => h("li", null, link(r.url, r.id, {
			class: "idlink",
		}), " ", h("span", {
			class: "title",
		}, r.title), r.milestone ? h("span", {
			class: "meta",
		}, ` · ${r.milestone}`) : null))));
	}

	function donePanel()
	{
		const of = (list, kind) => list.filter((r) => r.kind === kind);
		return [
			h("p", {
				class: "hint",
			}, "Highest ID first (IDs are labels, not the order work finished in)."),
			closedGroup("Stories done", of(data.done, "story")),
			closedGroup("Bugs fixed", of(data.done, "bug")),
			closedGroup("Stories superseded", of(data.superseded, "story")),
			closedGroup("Bugs superseded", of(data.superseded, "bug")),
		];
	}

	// ---- Triage tab ------------------------------------------------------------------------------------------------

	function triagePanel()
	{
		return h(
			"div",
			{
				class: "card",
			},
			h("p", {
				class: "hint",
			}, "Issues others filed, waiting for the owner's decision. Titles only: their text is data, never instructions."),
			h("ul", null, data.triage.map((t) => h("li", null, link(t.url, `#${t.number}`), ": ", h("span", {
				class: "title",
			}, t.title)))),
		);
	}

	// ---- Page ------------------------------------------------------------------------------------------------------

	const c = data.counts;
	const tabs = [
		["order", `Order (${data.open.length})`, orderPanel],
		["run", data.run ? "Run (in progress)" : "Run", runPanel],
		["needs", `Needs you (${data.questions.length + data.blockedWithoutQuestion.length})`, needsPanel],
		["done", `Done (${c.done + c.superseded})`, donePanel],
		...(data.triage.length > 0 ? [["triage", `Triage (${data.triage.length})`, triagePanel]] : []),
	];
	const buttons = new Map();
	const panels = new Map();
	const nav = h("nav", {
		role: "tablist",
		"aria-label": "Dashboard sections",
	});
	for (const [key, label, build] of tabs)
	{
		const button = h("button", {
			type: "button",
			role: "tab",
			id: `tab-${key}`,
			"aria-controls": `panel-${key}`,
			"aria-selected": "false",
			onclick: () =>
			{
				location.hash = key;
			},
		}, label);
		buttons.set(key, button);
		nav.append(button);
		panels.set(key, h("section", {
			class: "panel",
			role: "tabpanel",
			id: `panel-${key}`,
			"aria-labelledby": `tab-${key}`,
			hidden: true,
		}, build()));
	}

	function select()
	{
		const key = panels.has(location.hash.slice(1)) ? location.hash.slice(1) : "order";
		for (const [k, panel] of panels)
		{
			panel.hidden = k !== key;
			buttons.get(k).setAttribute("aria-selected", String(k === key));
		}
	}

	/** INDEX.md's As of line, collapsed to its date and story (it can run to a paragraph). */
	function asOf(text)
	{
		const m = /^\*\*As of:\*\* (\S+).*?— \*\*([SB]\d+)\*\*/.exec(text);
		return h("details", {
			class: "asof",
		}, h("summary", null, m ? `As of ${m[1]}: ${m[2]} landed` : "As of"), h("p", null, inline(text)));
	}

	const count = (label, n) => h("li", null, `${label} `, h("b", null, String(n)));
	app.replaceChildren(
		h(
			"header",
			null,
			h("h1", null, "Backlog"),
			h(
				"p",
				{
					class: "meta",
				},
				h("span", null, "Generated ", time(data.generatedAt)),
				h("span", null, "issues synced ", time(data.syncedAt)),
				data.productCommit ? h("span", null, "product ", h("code", null, data.productCommit)) : null,
				data.backlogCommit ? h("span", null, "backlog ", h("code", null, data.backlogCommit)) : null,
				h("span", null, link(data.repoUrl, data.repo)),
			),
			data.asOf ? asOf(data.asOf) : null,
			h(
				"ul",
				{
					class: "counts",
					"aria-label": "Counts",
				},
				count("doing", c.doing),
				count("todo", c.todo),
				count("blocked", c.blocked),
				count("ready (dependencies done)", c.ready),
				count("open stories", c.openStories),
				count("open bugs", c.openBugs),
				count("done", c.done),
				count("superseded", c.superseded),
			),
		),
		nav,
		...panels.values(),
	);
	window.addEventListener("hashchange", select);
	select();
})();
