/**
 * What a design-match spec (rule 22) needs to put the app in a drawn state and
 * photograph it. Specs live at `e2e/design/<story ID>.spec.ts`; each capture is
 * named after the ratified frame it is compared with.
 *
 * Captures are committed files, so they show only the dev fixture account
 * (ADR-028): no other personal data ever reaches a screenshot.
 */
import { mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { Page, TestInfo } from "@playwright/test";
import { captureStory, DESIGN_STORY_ENV } from "../select-specs.ts";
import { withWindowFitToPage } from "./__tests__/fit-window.js";

const REPO = join(dirname(fileURLToPath(import.meta.url)), "../..");

/** The pairing a frame is drawn at, from its `<screen>[-<state>]-<pairing>` name. */
function framePairing(frame: string): string
{
	return /-(mobile|medium|desktop)$/.exec(frame)?.[1] ?? "";
}

/**
 * Sign in as the dev fixture account through the header's "Sign in", which is
 * the dev sign-in locally (S59). Leaves the page on `path`.
 */
export async function signInDev(page: Page, path = "/games/2024-07-04"): Promise<void>
{
	await page.goto(path);
	await page.getByRole("button", {
		name: "Sign in",
	}).first().click();
	await page.getByRole("button", {
		name: "Account",
	}).waitFor();
}

/**
 * Open Settings the way a signed-in reader does: the header's Account icon opens a menu
 * (owner, 2026-11-12: "the user icon should provide a menu on click that offers: Settings,
 * Sign Out"), and its Settings item goes there.
 */
export async function openSettings(page: Page): Promise<void>
{
	await page.getByRole("button", {
		name: "Account",
	}).click();
	await page.getByRole("menuitem", {
		name: "Settings",
	}).click();
}

/**
 * Open the Plays room's last at-bat, which the ratified frames draw open (game-rooms DESIGN)
 * but which no longer opens by itself (owner, 2026-11-12: "the plays view shouldn't expand any
 * plays by default"). Waits for its catcher's view and then for its opening replay to end (the
 * at-bat's `data-replayed`, S204): until then the pitches not yet thrown are hidden, so a
 * photograph or a measurement taken earlier would catch the zone half drawn. Then scrolls back to
 * the top, since opening an at-bat scrolls it into view. Plays mounts only the open at-bat.
 * `waitForReplay: false` skips that wait, for a spec that only measures what the replay never moves (the cards'
 * heights, `e2e/flows/matchup-cards.spec.ts`), which would otherwise wait out a replay per opening and run near its
 * timeout. Every capture keeps the default.
 */
export async function openLastAtBat(page: Page, { waitForReplay = true }: { waitForReplay?: boolean } = {}): Promise<void>
{
	await page.locator("[id^=\"at-bat-\"]").last().locator("button[aria-expanded]").first().click();
	await page.getByTestId("catcher-view").waitFor();
	if (waitForReplay) await page.locator("[data-testid=at-bat-viewer][data-replayed=true]").waitFor();
	await page.evaluate(() => window.scrollTo(0, 0));
}

/**
 * Freeze the page's clock so dates and "Fetched … ago" don't move between runs.
 * Call before the first navigation.
 */
export async function freezeClock(page: Page, iso = "2024-07-04T23:00:00.000Z"): Promise<void>
{
	await page.clock.setFixedTime(new Date(iso));
}

/**
 * Answer one API path with a fixed status and JSON body, to reach states the dev
 * app can't (refusals, failures). With `method`, only that method is answered and
 * others go on to the app (a GET and a POST on one path can differ).
 */
export async function stubApi(page: Page, path: string, status: number, body: unknown, method?: string): Promise<void>
{
	await page.route(`**${path}`, (route) =>
	{
		if (method && route.request().method() !== method) return route.fallback();
		return route.fulfill({
			status,
			contentType: "application/json",
			body: JSON.stringify(body),
		});
	});
}

/** Hide the dev-only sign-in control (S59), which no frame draws. Call after the view is on screen. */
export async function hideDevControls(page: Page): Promise<void>
{
	await page.getByRole("button", {
		name: /^Dev sign-(in|out)/,
	}).evaluateAll((buttons) =>
	{
		for (const b of buttons) (b as HTMLElement).style.visibility = "hidden";
	});
}

/**
 * Photograph the page for `frame`. Under `pnpm design:capture <ID>` the file goes to
 * `docs/v3/design-checks/<ID>/<frame>.png`, never beside the frames (their folders are
 * sealed by manifests), and a test of any other story's spec throws there, writing
 * nothing (`captureStory`, S309); otherwise to Playwright's output folder, so a plain
 * run writes nothing to the tree. Refuses a frame drawn at another pairing.
 * The whole page by default; `viewport` takes one screen as it stands, scrolled where the
 * spec left it, for a frame that draws one screen (S202: game-rooms A9's
 * `plays-picker-pinned-mobile` and `plays-picker-end-mobile`, 390 × 844 each). `fitWindowToPage` takes a
 * whole-page photograph at medium or desktop with the window made as tall as the page (`withWindowFitToPage`,
 * which says why it is opt-in), for a frame whose state wouldn't survive the usual one (S204's open at-bat).
 */
export async function capture(page: Page, testInfo: TestInfo, frame: string, options: { viewport?: boolean;
	fitWindowToPage?: boolean; } = {}): Promise<void>
{
	if (framePairing(frame) !== testInfo.project.name)
	{
		throw new Error(`${frame} is drawn at ${framePairing(frame) || "no pairing"}, but this run is ${testInfo.project.name}`);
	}
	let path: string;
	if (process.env.BT_DESIGN_CAPTURE === "1")
	{
		// Only the run's own story's folder (S309): captureStory throws, before any folder is made or file
		// written, for a test whose spec is another story's. The spec that loaded the test names its story,
		// even when a shared module (shell-frames.ts) registered it: the root of the title path is that spec file.
		const dir = join(REPO, captureStory(testInfo.titlePath[0] ?? testInfo.file, process.env[DESIGN_STORY_ENV]));
		mkdirSync(dir, {
			recursive: true,
		});
		path = join(dir, `${frame}.png`);
	}
	else path = testInfo.outputPath(`${frame}.png`);
	// No frame draws a hover: park the pointer off every control (the last click left it on
	// one) and wait out the hover transitions (0.3–0.4s, styles.css) before the photograph.
	await page.mouse.move(0, 0);
	await page.waitForTimeout(500);
	const shoot = () => page.screenshot({
		path,
		fullPage: !options.viewport,
	});
	// A mobile capture is already at the 1 × 1 pairing Chromium lays a long page out at; see `withWindowFitToPage`.
	if (options.fitWindowToPage === true && !options.viewport && framePairing(frame) !== "mobile") await withWindowFitToPage(page, frame, shoot);
	else await shoot();
}

/**
 * The stubbed Live game for the design and flow specs (S267 AC 6; S204 and S268 reuse it). It lives in
 * `./__tests__/live-stub.ts`, which e2e's coverage leaves out by Vitest's default (any `__tests__` folder), as it
 * leaves out the specs: it runs only in a browser, never under e2e's unit tests, so counting its lines would
 * only push e2e's coverage under its floor.
 */
export { stubLiveGame } from "./__tests__/live-stub.js";
