/**
 * The layout host (S60): the one viewport read and the `variant` it hands to
 * pages, the header and drawer on mobile and medium, the rail on desktop, game
 * routes with the app header on mobile and medium (S285, A20 answer (b)) and without it on
 * desktop, the signed-out account control, and the page's end: no footer, only A13's Live
 * strip while the page's socket is open (S285).
 * Widths are set by answering `matchMedia` the way a browser that wide would.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { MantineProvider } from "@mantine/core";
import { QueryClientProvider } from "@tanstack/react-query";
import {
	cleanup, fireEvent, render, screen, waitFor, within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import postcss from "postcss";
import { useState } from "react";
import { MemoryRouter, useLocation } from "react-router-dom";
import {
	afterEach, beforeEach, describe, expect, it, vi,
} from "vitest";
import { createQueryClient } from "../api/queryClient.js";
import { DEV_SIGN_IN_TOKEN } from "../session/session.js";
import { SessionProvider } from "../session/SessionProvider.js";
import { setSessionToken } from "../session/token.js";
import { stubMeApi } from "../test/meApi.js";
import type { AfterUpdate } from "../pwa/afterUpdate.js";
import { AppShellLayout } from "./AppShellLayout.js";
import type { FooterMode, SetFooterMode } from "./footerMode.js";
import { useFooterMode } from "./footerMode.js";
import { VERSION_LINE } from "./version.js";

const WIDTHS = {
	mobile: 390,
	medium: 768,
	desktop: 1280,
} as const;

/** Answers `(min-width: Nem)` queries as a viewport `width` px wide (1em = 16px). */
function viewport(width: number)
{
	vi.spyOn(window, "matchMedia").mockImplementation((query: string) =>
	{
		const min = /min-width:\s*([\d.]+)em/.exec(query);
		return {
			matches: min ? width >= Number(min[1]) * 16 : false,
			media: query,
			onchange: null,
			addListener: () => undefined,
			removeListener: () => undefined,
			addEventListener: () => undefined,
			removeEventListener: () => undefined,
			dispatchEvent: () => false,
		};
	});
}

function CurrentPath()
{
	return <output aria-label="path">{useLocation().pathname}</output>;
}

/** A page that tells the shell its footer mode, as the real pages do through `useFooterMode`. */
function Page({
	variant, setFooter, mode,
}: { variant: string;
	setFooter: SetFooterMode;
	mode: FooterMode; })
{
	useFooterMode(setFooter, mode);
	return <output aria-label="variant">{variant}</output>;
}

function renderShell(path: string, width: number, mode: FooterMode = "plain", pointer: AfterUpdate | null = null)
{
	viewport(width);
	render(
		<MantineProvider>
			<QueryClientProvider client={createQueryClient()}>
				<SessionProvider>
					<MemoryRouter initialEntries={[path]}>
						<AppShellLayout pointer={pointer}>
							{(variant, setFooter) => <Page variant={variant} setFooter={setFooter} mode={mode} />}
						</AppShellLayout>
						<CurrentPath />
					</MemoryRouter>
				</SessionProvider>
			</QueryClientProvider>
		</MantineProvider>,
	);
}

/** Opens the mobile/medium drawer through the header's burger and returns it. */
async function openDrawer()
{
	await userEvent.click(within(screen.getByRole("banner")).getByRole("button", {
		name: "Open navigation",
	}));
	return screen.findByRole("dialog");
}

beforeEach(() =>
{
	setSessionToken(null);
	stubMeApi();
});

afterEach(() =>
{
	cleanup();
	vi.restoreAllMocks();
	vi.unstubAllGlobals();
});

describe("layout variant", () =>
{
	for (const [variant, width] of Object.entries(WIDTHS))
	{
		it(`passes variant "${variant}" to the page at ${width}px`, () =>
		{
			renderShell("/games/2024-07-04", width);
			expect(screen.getByLabelText("variant")).toHaveTextContent(variant);
		});
	}
});

describe("the drawer's version link and More (S285 AC 3, AC 4)", () =>
{
	for (const variant of ["mobile", "medium"] as const)
	{
		it(`S285 AC 4: ${variant}, signed out: the drawer's version link, plain on /standings, opens /changelog and closes the drawer`, async () =>
		{
			renderShell("/standings", WIDTHS[variant]);
			const drawer = await openDrawer();
			const link = within(drawer).getByTestId("version-line");
			expect(link).toHaveAttribute("href", "/changelog");
			expect(link.getAttribute("aria-label")?.startsWith(VERSION_LINE)).toBe(true);
			expect(link).not.toHaveAttribute("aria-current");
			expect(link.style.background).toBe("transparent");
			await userEvent.click(link);
			expect(screen.getByLabelText("path")).toHaveTextContent(/^\/changelog$/);
			await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
		});

		it(`S285 AC 4: ${variant}: on /changelog the drawer's version link is current and no nav item is active`, async () =>
		{
			renderShell("/changelog", WIDTHS[variant]);
			const drawer = await openDrawer();
			const link = within(drawer).getByTestId("version-line");
			expect(link).toHaveAttribute("aria-current", "page");
			expect(link.style.background).toBe("var(--bt-primary)");
			const current = within(drawer).getAllByRole("link").filter((a) => a.getAttribute("aria-current") === "page");
			expect(current).toEqual([link]);
		});

		it(`S285 AC 3: ${variant}: More left expanded in the drawer starts collapsed when the drawer opens again`, async () =>
		{
			renderShell("/standings", WIDTHS[variant]);
			let drawer = await openDrawer();
			await userEvent.click(within(drawer).getByRole("button", {
				name: "More",
			}));
			expect(within(drawer).getByRole("button", {
				name: "More",
			})).toHaveAttribute("aria-expanded", "true");
			await userEvent.keyboard("{Escape}");
			await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
			drawer = await openDrawer();
			expect(within(drawer).getByRole("button", {
				name: "More",
			})).toHaveAttribute("aria-expanded", "false");
			expect(within(drawer).queryByRole("link", {
				name: "About",
			})).toBeNull();
		});

		it(`S285 AC 3: ${variant}: reopened while its close is still running, the drawer starts More collapsed`, async () =>
		{
			renderShell("/standings", WIDTHS[variant]);
			const first = await openDrawer();
			await userEvent.click(within(first).getByRole("button", {
				name: "More",
			}));
			fireEvent.keyDown(first, {
				key: "Escape",
			});
			// Still mounted: the close transition is running.
			expect(screen.queryByRole("dialog")).not.toBeNull();
			fireEvent.click(within(screen.getByRole("banner")).getByRole("button", {
				name: "Open navigation",
			}));
			const again = await screen.findByRole("dialog");
			expect(within(again).getByRole("button", {
				name: "More",
			})).toHaveAttribute("aria-expanded", "false");
		});

		it(`S285 AC 3: ${variant}: choosing a link in More opens its page and closes the drawer`, async () =>
		{
			renderShell("/standings", WIDTHS[variant]);
			const drawer = await openDrawer();
			await userEvent.click(within(drawer).getByRole("button", {
				name: "More",
			}));
			await userEvent.click(within(drawer).getByRole("link", {
				name: "About",
			}));
			expect(screen.getByLabelText("path")).toHaveTextContent(/^\/about$/);
			await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
		});
	}
});

describe("mobile and medium header + drawer", () =>
{
	for (const variant of ["mobile", "medium"] as const)
	{
		it(`${variant}: header with burger, wordmark and account control; the burger opens the drawer, which closes on navigate`, async () =>
		{
			renderShell("/games/2024-07-04", WIDTHS[variant]);
			const header = screen.getByRole("banner");
			expect(within(header).getByRole("img", {
				name: "Baseball Theater",
			})).toBeInTheDocument();
			expect(await within(header).findByRole("button", {
				name: "Sign in",
			})).toBeInTheDocument();
			expect(screen.queryByRole("navigation")).toBeNull();

			await userEvent.click(within(header).getByRole("button", {
				name: "Open navigation",
			}));
			const drawer = await screen.findByRole("dialog");
			await userEvent.click(within(drawer).getByRole("link", {
				name: "Standings",
			}));
			expect(screen.getByLabelText("path")).toHaveTextContent(/^\/standings$/);
			await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
		});

		it(`${variant}: on the home page / the drawer marks Scoreboard current, filled Primary (#412: / shows the scoreboard in place)`, async () =>
		{
			renderShell("/", WIDTHS[variant]);
			const drawer = await openDrawer();
			const current = within(drawer).getAllByRole("link").filter((a) => a.getAttribute("aria-current") === "page");
			expect(current).toHaveLength(1);
			expect(current[0]).toHaveTextContent("Scoreboard");
			expect(current[0]?.style.background).toBe("var(--bt-primary)");
		});
	}

	it("mobile: the drawer's wordmark goes home and closes the drawer (owner, 2026-11-12: \"clicking the logo should go to the home page\")", async () =>
	{
		renderShell("/standings", WIDTHS.mobile);
		await userEvent.click(within(screen.getByRole("banner")).getByRole("button", {
			name: "Open navigation",
		}));
		const drawer = await screen.findByRole("dialog");
		await userEvent.click(within(drawer).getByRole("link", {
			name: "Baseball Theater home",
		}));
		expect(screen.getByLabelText("path")).toHaveTextContent(/^\/$/);
		await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
	});
});

describe("desktop rail", () =>
{
	it("desktop: the 240px rail is the navigation and there is no burger", () =>
	{
		renderShell("/games/2024-07-04", WIDTHS.desktop);
		const rail = screen.getByRole("navigation", {
			name: "Main",
		});
		expect(rail.style.width).toBe("240px");
		// One logo on desktop, the rail's (owner, 2026-11-12: "The rightmost one should go away on desktop").
		expect(screen.getAllByRole("img", {
			name: "Baseball Theater",
		})).toHaveLength(1);
		expect(within(rail).getByRole("link", {
			name: "Baseball Theater home",
		})).toHaveAttribute("href", "/");
		expect(screen.queryByRole("button", {
			name: "Open navigation",
		})).toBeNull();
		expect(within(rail).getByTestId("version-line")).toHaveTextContent(/^dev \(unknown\)$/);
	});

	const cases: [string, string][] = [
		// `/` and `/games` render the scoreboard in place (#412), so they light Scoreboard too.
		["/", "Scoreboard"],
		["/games", "Scoreboard"],
		["/games/2024-07-04", "Scoreboard"],
		["/game/745001/live", "Scoreboard"],
		["/standings", "Standings"],
		["/search", "Search"],
	];
	for (const [path, section] of cases)
	{
		it(`rail: ${path} marks exactly one aria-current item, ${section}`, () =>
		{
			renderShell(path, WIDTHS.desktop);
			const rail = screen.getByRole("navigation", {
				name: "Main",
			});
			const current = within(rail).getAllByRole("link").filter((link) => link.getAttribute("aria-current") === "page");
			expect(current).toHaveLength(1);
			expect(current[0]).toHaveTextContent(section);
		});
	}
});

describe("game route", () =>
{
	for (const variant of ["mobile", "medium"] as const)
	{
		it(`S285 AC 2: game route on ${variant}: the app's top bar is always shown, so its menu button opens the drawer with More and the menu's foot`, async () =>
		{
			renderShell("/game/745001", WIDTHS[variant]);
			const header = screen.getByRole("banner");
			expect(screen.getByLabelText("variant")).toHaveTextContent(variant);
			// The header comes before the page, whose game top bar sits under it.
			expect(header.compareDocumentPosition(screen.getByRole("main")) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
			const drawer = await openDrawer();
			expect(within(drawer).getByRole("button", {
				name: "More",
			})).toBeInTheDocument();
			expect(within(drawer).getByTestId("menu-foot")).toContainElement(within(drawer).getByTestId("version-line"));
			expect(within(drawer).getByRole("link", {
				name: "Attributions",
			})).toHaveAttribute("href", "/attributions");
		});
	}

	for (const variant of ["mobile", "medium"] as const)
	{
		it(`S285 AC 2 game pointer: ${variant} game route after an update: A17's notice shows and no pointer is aimed at the app header's menu button`, () =>
		{
			const pointer: AfterUpdate = {
				release: "v3.2.0",
				end: vi.fn(),
				timeLeft: () => 10_000,
			};
			renderShell("/game/745001", WIDTHS[variant], "plain", pointer);
			expect(screen.getByTestId("after-update-notice")).toBeInTheDocument();
			expect(screen.queryByTestId("after-update-pointer")).toBeNull();
			expect(within(screen.getByRole("banner")).getByRole("button", {
				name: "Open navigation",
			})).not.toHaveAttribute("aria-describedby");
		});
	}

	it("S285 AC 2 game pointer: off a game route at mobile the same pointer is aimed at the menu button (the contrast)", () =>
	{
		const pointer: AfterUpdate = {
			release: "v3.2.0",
			end: vi.fn(),
			timeLeft: () => 10_000,
		};
		renderShell("/standings", WIDTHS.mobile, "plain", pointer);
		expect(screen.queryByTestId("after-update-notice")).toBeNull();
		const shown = screen.getByTestId("after-update-pointer");
		expect(within(screen.getByRole("banner")).getByRole("button", {
			name: "Open navigation",
		}).getAttribute("aria-describedby")).toBe(shown.closest("[id]")?.id ?? shown.id);
	});

	for (const how of ["the notice's tap", "the menu button"] as const)
	{
		// The menu button opens the drawer behind the modal; the notice's tap opens the modal alone (owner, 2026-12-03:
		// "Open both").
		it(`S285 AC 2 game pointer: mobile game route, ${how}: the moment ends exactly once and the change log's modal opens${how === "the menu button" ? ", the drawer behind it" : ", the drawer stays closed"}`, async () =>
		{
			const end = vi.fn();
			renderShell("/game/745001", WIDTHS.mobile, "plain", {
				release: "v3.2.0",
				end,
				timeLeft: () => 10_000,
			});
			if (how === "the menu button")
			{
				await userEvent.click(within(screen.getByRole("banner")).getByRole("button", {
					name: "Open navigation",
				}));
			}
			else
			{
				await userEvent.click(within(screen.getByTestId("after-update-notice")).getByRole("button"));
			}
			expect(end).toHaveBeenCalledTimes(1);
			expect(await screen.findByTestId("changelog-modal")).toBeInTheDocument();
			expect(screen.queryAllByRole("dialog").filter((d) => within(d).queryByTestId("menu-foot"))).toHaveLength(how === "the menu button" ? 1 : 0);
		});
	}

	it("S285 AC 2: game route on desktop: no app header, the rail stays with its foot", () =>
	{
		renderShell("/game/745001", WIDTHS.desktop);
		expect(screen.queryByRole("banner")).toBeNull();
		const rail = screen.getByRole("navigation", {
			name: "Main",
		});
		expect(within(rail).getByTestId("menu-foot")).toBeInTheDocument();
	});
});

describe("account control, signed out and signed in", () =>
{
	it("signed out: Sign in beside the account icon starts sign-in, and the rail has no Settings", async () =>
	{
		renderShell("/games/2024-07-04", WIDTHS.desktop);
		const rail = screen.getByRole("navigation", {
			name: "Main",
		});
		await userEvent.click(await screen.findByRole("button", {
			name: "Sign in",
		}));
		// signIn() is the dev sign-in locally (S59): the session turns signed in.
		expect(await screen.findByRole("button", {
			name: "Account",
		})).toBeInTheDocument();
		expect(within(rail).getByRole("link", {
			name: "Settings",
		})).toBeInTheDocument();
	});

	it("signed out: the rail has no Settings item", async () =>
	{
		renderShell("/games/2024-07-04", WIDTHS.desktop);
		await screen.findByRole("button", {
			name: "Sign in",
		});
		expect(screen.queryByRole("link", {
			name: "Settings",
		})).toBeNull();
	});

	it("signed in: the account control's menu leads to Settings", async () =>
	{
		setSessionToken(DEV_SIGN_IN_TOKEN);
		renderShell("/games/2024-07-04", WIDTHS.mobile);
		await userEvent.click(await screen.findByRole("button", {
			name: "Account",
		}));
		await userEvent.click(await screen.findByRole("menuitem", {
			name: "Settings",
		}));
		expect(screen.getByLabelText("path")).toHaveTextContent(/^\/settings$/);
		expect(screen.queryByRole("button", {
			name: "Sign in",
		})).toBeNull();
	});
});

describe("no footer; the Live strip at the page's bottom (S285 AC 1; #525)", () =>
{
	const CREDIT = "Video is from MLBAM and data is sourced from MLB and others.";

	// The owner, 2026-12-01: "Put it at the bottom as if the footer were still there but 0 height". jsdom lays
	// nothing out and loads no stylesheet, so this checks the flex chain that puts it there in a browser: the
	// shell is at least the window's height (`.bt-shell`, `100dvh` after a `100vh` fallback), its content column
	// stretches to it, and `<main>` takes the leftover height, so the strip after it ends at the window's bottom
	// on a short page (A18, A20); taller content pushes it down. The strip itself is never pinned.
	it("the shell's stylesheet rule is at least the window's height: 100vh, then 100dvh where supported", () =>
	{
		const sheet = postcss.parse(readFileSync(join(dirname(fileURLToPath(import.meta.url)), "../styles.css"), "utf8"));
		const heights: string[] = [];
		sheet.walkRules(".bt-shell", (rule) =>
		{
			rule.walkDecls("min-height", (declaration) =>
			{
				heights.push(declaration.value);
			});
		});
		expect(heights).toEqual(["100vh", "100dvh"]);
	});

	for (const who of ["signed out", "signed in"] as const)
	{
		for (const live of [false, true])
		{
			for (const [name, width] of [["mobile", WIDTHS.mobile], ["desktop", WIDTHS.desktop]] as const)
			{
				it(`S285 AC 1 ${who}, ${live ? "live" : "not live"}, ${name}: no footer, no footer headings and no credit line anywhere in the shell; ${live ? "the strip is the last thing after <main>" : "no strip"}`, async () =>
				{
					if (who === "signed in") setSessionToken(DEV_SIGN_IN_TOKEN);
					renderShell("/games/2024-07-04", width, live ? "live" : "plain");
					await screen.findByRole("button", {
						name: who === "signed in" ? "Account" : "Sign in",
					});
					expect(screen.queryByRole("contentinfo")).toBeNull();
					expect(document.querySelector("footer")).toBeNull();
					expect(screen.queryByTestId("site-footer")).toBeNull();
					for (const heading of ["Baseball Theater", "Legal"]) expect(screen.queryByText(heading, {
						selector: "p, h1, h2, h3, h4, h5, h6",
					})).toBeNull();
					expect(document.body.textContent).not.toContain(CREDIT);
					const main = screen.getByRole("main");
					const column = main.parentElement!;
					expect(column.parentElement).toHaveClass("bt-shell");
					expect(column.style.display).toBe("flex");
					expect(column.style.flexDirection).toBe("column");
					expect(main.style.flexGrow).toBe("1");
					const strip = screen.queryByTestId("footer-live-strip");
					if (!live)
					{
						expect(strip).toBeNull();
						expect(main.nextElementSibling).toBeNull();
						return;
					}
					expect(strip).not.toBeNull();
					expect(strip!.previousElementSibling).toBe(main);
					expect(strip!.nextElementSibling).toBeNull();
					expect(strip!.childElementCount).toBe(1);
					expect(strip).toHaveTextContent("Live Data · Active");
					expect(strip!.style.position).toBe("");
				});
			}
		}
	}

	it("S285 AC 1: the strip goes when the page's mode turns from live to plain (its socket closed), the shell staying mounted", async () =>
	{
		viewport(WIDTHS.mobile);
		function Toggle({ setFooter }: { setFooter: SetFooterMode })
		{
			const [live, setLive] = useState(true);
			useFooterMode(setFooter, live ? "live" : "plain");
			return <button type="button" onClick={() => setLive(false)}>socket closes</button>;
		}
		render(
			<MantineProvider>
				<QueryClientProvider client={createQueryClient()}>
					<SessionProvider>
						<MemoryRouter initialEntries={["/games/2024-07-04"]}>
							<AppShellLayout>
								{(_variant, setFooter) => <Toggle setFooter={setFooter} />}
							</AppShellLayout>
						</MemoryRouter>
					</SessionProvider>
				</QueryClientProvider>
			</MantineProvider>,
		);
		const main = screen.getByRole("main");
		expect(main.nextElementSibling).toBe(screen.getByTestId("footer-live-strip"));
		await userEvent.click(screen.getByRole("button", {
			name: "socket closes",
		}));
		expect(screen.queryByTestId("footer-live-strip")).toBeNull();
		expect(screen.getByRole("main")).toBe(main);
	});
});
