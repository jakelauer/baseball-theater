// @vitest-environment jsdom
/// <reference lib="dom" />
/// <reference lib="dom.iterable" />
/**
 * dashboard-client.mjs, the dashboard's page script, run in jsdom over the data dashboard.ts shapes: hostile strings stay
 * text (no markup they spell becomes an element, no link leaves https), empty states say so, and the filters and the
 * dependency highlight work.
 */
import {
	afterEach, describe, expect, it,
} from "vitest";
import type { DashboardData } from "./dashboard.ts";
import {
	clientScript, dashboardData, embedJson,
} from "./dashboard.ts";
import { emptyInput, fixtureInput } from "./dashboard-fixture.ts";

/** Mounts the page for `data` as dashboard.ts renders it (the data element, then the script) and runs the script. */
function mount(data: DashboardData): void
{
	document.body.replaceChildren();
	const app = document.createElement("div");
	app.id = "app";
	const json = document.createElement("script");
	json.type = "application/json";
	json.id = "dashboard-data";
	// The escaped JSON exactly as the page embeds it, read back by the browser's own parser.
	json.textContent = embedJson(data);
	document.body.append(app, json);
	location.hash = "";
	new Function(clientScript())();
}

const panel = (key: string) => document.getElementById(`panel-${key}`)!;
const visibleRows = () => [...document.querySelectorAll<HTMLTableRowElement>("table.order tbody tr")].filter((tr) => !tr.hidden).map((tr) => tr.id);
const input = (el: HTMLInputElement | HTMLSelectElement, value: string | boolean) =>
{
	if (typeof value === "boolean")
	{
		(el as HTMLInputElement).checked = value;
	}
	else
	{
		el.value = value;
	}
	el.dispatchEvent(new Event("input"));
};

// jsdom lays nothing out, so it has no scrollIntoView; the page calls it when a dependency chip focuses a row.
Element.prototype.scrollIntoView = () => undefined;

afterEach(() => document.body.replaceChildren());

describe("the page script", () =>
{
	it("keeps hostile strings as text and links only to https", () =>
	{
		const data = dashboardData(fixtureInput());
		// Tampered data, as if the generator had let one through: the page itself must still refuse it.
		data.open[0]!.url = "javascript:alert(1)";
		mount(data);
		expect(document.querySelectorAll("#app img, #app svg, #app iframe, #app script, #app [onerror]")).toHaveLength(0);
		// The page's own <b> labels are fine; the triage title's "<b>x</b>" must not have become one.
		expect([...document.querySelectorAll("#app b")].map((b) => b.textContent)).not.toContain("x");
		const hrefs = [...document.querySelectorAll("#app a")].map((a) => a.getAttribute("href"));
		expect(hrefs.length).toBeGreaterThan(10);
		expect(hrefs.every((h) => h!.startsWith("https://"))).toBe(true);
		// The hostile title and the triage title are on the page as text.
		expect(document.getElementById("row-S9")!.textContent).toContain("</script><img src=x onerror=alert(1)>");
		expect(panel("triage").textContent).toContain("<b>x</b>");
		// The question's javascript: link is text; its https link is a link.
		const question = panel("needs").textContent!;
		expect(question).toContain("a link");
		expect([...panel("needs").querySelectorAll("a")].map((a) => a.getAttribute("href"))).toContain("https://example.com/x");
	});

	it("shows readiness, the run's words and the closed lists with titles", () =>
	{
		mount(dashboardData(fixtureInput()));
		expect(document.getElementById("row-S2")!.textContent).toContain("✓ Ready (dependencies done)");
		expect(document.getElementById("row-S3")!.textContent).toContain("Waits for S2 (todo)");
		expect(document.getElementById("row-S4")!.textContent).toContain("In progress");
		expect(document.getElementById("row-B71")!.textContent).toContain("— (not accepted)");
		const run = panel("run").textContent!;
		expect(run).toContain("New-story hold on");
		expect(run).toContain("parked for the owner");
		expect(run).toContain("not started");
		expect(run).toContain("Backlog review: score 7 of 10 against threshold 6");
		expect(run).toContain("Doc parity review: not scored since it last ran");
		expect(run).toContain("1 of 10 stories merged since it last ran (S4)");
		expect(run).not.toMatch(/\bnot due\b/);
		const done = panel("done").textContent!;
		expect(done).toContain("Highest ID first");
		expect(done).toContain("B60 Fixed bug");
	});

	it("filters rows and highlights an item's dependencies and dependents", () =>
	{
		mount(dashboardData(fixtureInput()));
		const all = visibleRows();
		expect(all).toHaveLength(12);
		const [search, kind, status] = [...panel("order").querySelectorAll<HTMLInputElement & HTMLSelectElement>(".filters input[type=search], .filters select")];
		const ready = panel("order").querySelector<HTMLInputElement>(".filters input[type=checkbox]")!;
		input(ready, true);
		expect(visibleRows()).toEqual(["row-S31", "row-B70", "row-S2", "row-S9", "row-S15"].sort((a, b) => all.indexOf(a) - all.indexOf(b)));
		input(ready, false);
		input(kind!, "bug");
		expect(visibleRows()).toEqual(["row-B70", "row-B71"]);
		input(kind!, "");
		input(status!, "blocked");
		expect(visibleRows()).toEqual(["row-S5", "row-S6"]);
		input(status!, "");
		input(search!, "waits for s2");
		expect(visibleRows()).toEqual(["row-S3"]);

		// S3's dependency chip S2 is hidden by the search: clicking it focuses S2 and clears the filters.
		document.querySelector<HTMLButtonElement>("#row-S3 button.chip")!.click();
		expect(visibleRows()).toHaveLength(12);
		expect(document.getElementById("row-S2")!.classList.contains("focus")).toBe(true);
		expect(document.getElementById("row-S3")!.classList.contains("is-dependent")).toBe(true);
		expect(document.querySelector(".focusbar")!.textContent).toContain("Filters cleared to show it.");
		// A chip click always focuses (never toggles off); the row's own # button toggles.
		document.querySelector<HTMLButtonElement>("#row-S3 button.chip")!.click();
		expect(document.getElementById("row-S2")!.classList.contains("focus")).toBe(true);
		const pos = document.querySelector<HTMLButtonElement>("#row-S2 .pos button")!;
		expect(pos.getAttribute("aria-pressed")).toBe("true");
		pos.click();
		expect(document.querySelectorAll("tr.focus, tr.is-dep, tr.is-dependent")).toHaveLength(0);
		expect((document.querySelector(".focusbar") as HTMLElement).hidden).toBe(true);
		// S7's design S31 is open: focusing S7 marks S31 as a dependency.
		document.querySelector<HTMLButtonElement>("#row-S7 .pos button")!.click();
		expect(document.getElementById("row-S31")!.classList.contains("is-dep")).toBe(true);
	});

	it("switches tabs by the URL's hash", () =>
	{
		mount(dashboardData(fixtureInput()));
		expect(panel("order").hidden).toBe(false);
		location.hash = "run";
		window.dispatchEvent(new HashChangeEvent("hashchange"));
		expect(panel("order").hidden).toBe(true);
		expect(panel("run").hidden).toBe(false);
		expect(document.getElementById("tab-run")!.getAttribute("aria-selected")).toBe("true");
	});

	it("says so when everything is empty", () =>
	{
		mount(dashboardData(emptyInput()));
		expect(panel("order").textContent).toContain("Nothing is open.");
		expect(panel("run").textContent).toContain("No run in progress");
		expect(panel("run").textContent).toContain("No claims in flight.");
		expect(panel("needs").textContent).toContain("No open questions.");
		expect(panel("needs").textContent).toContain("None: every blocked item has a question.");
		expect(document.getElementById("panel-triage")).toBeNull();
		expect(panel("done").textContent).toContain("Stories done (0)");
	});
});
