/**
 * S67: the scoreboard's game-row slot on the S65 fixtures — SF @ NYM final
 * (`schedule-2026-09-05.json`) and 823823 in progress and before first pitch
 * (`schedule-823823-moments.json`) — and the Game-Row Slot setting that picks it.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { AccountSettings, GameRowSlot as Setting } from "@bt/domain/settings";
import { gamePhase, roomsForPhase } from "@bt/domain/game-phase";
import { DEFAULT_SETTINGS } from "@bt/domain/settings";
import { MantineProvider } from "@mantine/core";
import { QueryClientProvider } from "@tanstack/react-query";
import {
	cleanup, render, screen, waitFor, within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
	MemoryRouter, Route, Routes,
} from "react-router-dom";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import { createQueryClient } from "../../api/queryClient.js";
import type { ScheduleDayPayload } from "../../api/schedule.js";
import { ScoreboardPage } from "../../pages/ScoreboardPage.js";
import { SettingsPage } from "../../pages/SettingsPage.js";
import { DEV_SIGN_IN_TOKEN } from "../../session/session.js";
import { SessionProvider } from "../../session/SessionProvider.js";
import { setSessionToken } from "../../session/token.js";
import { SettingsSync } from "../../settings/SettingsSync.js";
import {
	resetSettings, setGameRowSlot, setHideScores,
} from "../../settings/store.js";
import { clearPersonalData } from "../../storage/storage.js";
import { jsonResponse } from "../../test/jsonResponse.js";
import { DEV_ACCOUNT } from "../../test/meApi.js";
import { GameRowSlot } from "./GameRowSlot.js";
import { ScoreboardModule } from "./ScoreboardModule.js";
import type { ScoreboardGame } from "./ScoreboardModule.js";

const FIXTURES = join(dirname(fileURLToPath(import.meta.url)), "../../../../fixtures");

function read<T>(name: string): T
{
	return JSON.parse(readFileSync(join(FIXTURES, name), "utf8")) as T;
}

const SCHEDULE = read<ScheduleDayPayload>("schedule-2026-09-05.json");
const MOMENTS = read<{ pregame: ScoreboardGame;
	live: ScoreboardGame; }>("schedule-823823-moments.json");
const GAMES: Record<"final" | "live" | "pregame", ScoreboardGame> = {
	final: SCHEDULE.games[0]!,
	live: MOMENTS.live,
	pregame: MOMENTS.pregame,
};

function renderSlot(game: ScoreboardGame, setting: Setting, scoresHidden = false)
{
	return render(
		<MantineProvider>
			<MemoryRouter>
				<GameRowSlot game={game} setting={setting} scoresHidden={scoresHidden} />
			</MemoryRouter>
		</MantineProvider>,
	);
}

/** `game` carrying S161's line: the home team's chance after each at-bat, the last one current. */
function withLine(game: ScoreboardGame, home: number[]): ScoreboardGame
{
	return {
		...game,
		winProbability: {
			points: home,
			current: home.at(-1)!,
		},
	};
}

/** The y of the last point of an SVG path (`M x,y L x,y …`). */
function lastY(path: Element): number
{
	return Number(path.getAttribute("d")!.trim().split(/[ML]/).at(-1)!.split(",")[1]);
}

afterEach(() =>
{
	cleanup();
	vi.unstubAllGlobals();
	setSessionToken(null);
	resetSettings();
	clearPersonalData();
});

describe("GameRowSlot Status (S67)", () =>
{
	it("pitchers of record on a final: W and L as MLB named them, no S when there was no save", () =>
	{
		renderSlot(GAMES.final, "status");
		const slot = within(screen.getByTestId("slot-pitchers"));
		expect(slot.getByText("W: A. Molina")).toBeInTheDocument();
		expect(slot.getByText("L: Z. Thornton")).toBeInTheDocument();
		expect(slot.queryByText(/^S:/)).toBeNull();
	});

	it("count on a live game: the shared BaseDiamond (bases loaded) beside the count as shorthand text, no pips, then AB / P", () =>
	{
		renderSlot(GAMES.live, "status");
		const slot = within(screen.getByTestId("slot-count"));
		expect(slot.getByRole("img", {
			name: "Runners on second, third, first",
		})).toBeInTheDocument();
		expect(slot.getByText("2-2, 2 out")).toBeInTheDocument();
		expect(slot.queryByTestId(/^pips-/)).toBeNull();
		expect(slot.getByText("AB: A. Bregman")).toBeInTheDocument();
		expect(slot.getByText("P: R. Gusto")).toBeInTheDocument();
	});

	it("S171 AC 1: before first pitch Status draws no box at all; the probables are in the row's body", () =>
	{
		// The component itself returns null, not an empty box.
		expect(GameRowSlot({
			game: GAMES.pregame,
			setting: "status",
		})).toBeNull();
		const { container } = renderSlot(GAMES.pregame, "status");
		expect(screen.queryByTestId("game-row-slot")).toBeNull();
		expect(container.querySelector("[data-occupant]")).toBeNull();
	});
});

describe("GameRowSlot Room Menu (S67)", () =>
{
	it.each(["pregame", "live", "final"] as const)("room menu: %s lists exactly roomsForPhase as links to /game/:pk/:room", (phase) =>
	{
		const game = GAMES[phase];
		expect(gamePhase(game.status.codedGameState)).toBe(phase);
		renderSlot(game, "roomMenu");
		const links = within(screen.getByTestId("slot-room-menu")).getAllByRole("link");
		const rooms = roomsForPhase(phase, true);
		expect(links.map((l) => l.textContent?.toLowerCase())).toEqual([...rooms]);
		expect(links.map((l) => l.getAttribute("href"))).toEqual(rooms.map((room) => `/game/${game.gamePk}/${room}`));
	});
});

describe("GameRowSlot Win Probability (S108, shell-scoreboard A7)", () =>
{
	it("S108 AC 2 scheduled: with Win Probability chosen a scheduled row has both probables in its body and no slot box", async () =>
	{
		vi.stubGlobal("fetch", vi.fn(async () =>
		{
			throw new Error("offline");
		}));
		await setGameRowSlot("winProbability");
		// A line on the payload changes nothing before first pitch.
		render(
			<MantineProvider>
				<MemoryRouter>
					<ScoreboardModule game={withLine(GAMES.pregame, [50])} />
				</MemoryRouter>
			</MantineProvider>,
		);
		const card = screen.getByTestId("scoreboard-module");
		expect(card).toHaveAttribute("data-phase", "pregame");
		expect(within(card).queryByTestId("game-row-slot")).toBeNull();
		expect(within(card).getByTestId("game-row-slot-space")).toBeInTheDocument();
		expect(within(card).getAllByTestId("row-probable").map((cell) => cell.querySelector("p")?.textContent)).toEqual(["J. Assad (R)", "R. Gusto (R)"]);
	});

	it("S108 AC 3 live: the line so far rising toward the away team, each team's chance beside its name, no other text", async () =>
	{
		// The home team's chance falls to 22, so the away team's line ends at 78, above the 50% line.
		renderSlot(withLine(GAMES.live, [50, 44, 30, 22]), "winProbability");
		// The occupant loads lazily (ADR-026): wait for it.
		await screen.findByTestId("slot-win-probability");
		const slot = screen.getByTestId("game-row-slot");
		expect(slot).toHaveAttribute("data-occupant", "winProbability");
		expect(within(slot).getByTestId("slot-win-probability-away").textContent).toBe("CHC 78%");
		expect(within(slot).getByTestId("slot-win-probability-home").textContent).toBe("MIA 22%");
		// The away label above the line, the home label below it.
		const away = within(slot).getByTestId("slot-win-probability-away");
		const chart = within(slot).getByTestId("slot-win-probability-chart");
		const home = within(slot).getByTestId("slot-win-probability-home");
		expect(away.compareDocumentPosition(chart) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
		expect(chart.compareDocumentPosition(home) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
		const line = within(slot).getByTestId("slot-win-probability-line");
		expect(line).toHaveAttribute("data-points", "4");
		const midline = Number(within(slot).getByTestId("slot-win-probability-midline").getAttribute("y1"));
		expect(lastY(line)).toBeLessThan(midline);
		expect(within(slot).getByTestId("slot-win-probability-area")).toBeInTheDocument();
		expect(slot.textContent).toBe("CHC 78%MIA 22%");
	});

	it("S108 AC 3 live: an away chance under 50 ends the line under the 50% line", async () =>
	{
		renderSlot(withLine(GAMES.live, [50, 70]), "winProbability");
		// The occupant loads lazily (ADR-026): wait for it.
		await screen.findByTestId("slot-win-probability");
		const slot = screen.getByTestId("game-row-slot");
		const midline = Number(within(slot).getByTestId("slot-win-probability-midline").getAttribute("y1"));
		expect(lastY(within(slot).getByTestId("slot-win-probability-line"))).toBeGreaterThan(midline);
		expect(within(slot).getByTestId("slot-win-probability-away").textContent).toBe("CHC 30%");
	});

	it("S108 AC 3 final: the whole game's line with the names only, no % anywhere", async () =>
	{
		renderSlot(withLine(GAMES.final, [50, 62, 81, 100]), "winProbability");
		// The occupant loads lazily (ADR-026): wait for it.
		await screen.findByTestId("slot-win-probability");
		const slot = screen.getByTestId("game-row-slot");
		expect(slot).toHaveAttribute("data-occupant", "winProbability");
		expect(within(slot).getByTestId("slot-win-probability-line")).toHaveAttribute("data-points", "4");
		expect(within(slot).getByTestId("slot-win-probability-away").textContent).toBe("SF");
		expect(within(slot).getByTestId("slot-win-probability-home").textContent).toBe("NYM");
		expect(slot.textContent).toBe("SFNYM");
		expect(slot.textContent).not.toContain("%");
	});

	it("S108 AC 3 hidden live: both names stay, each chance reads –, and Hidden with scores stands where the line was", async () =>
	{
		renderSlot(withLine(GAMES.live, [50, 22]), "winProbability", true);
		// The occupant loads lazily (ADR-026): wait for it.
		await screen.findByTestId("slot-win-probability");
		const slot = screen.getByTestId("game-row-slot");
		expect(within(slot).getByTestId("slot-win-probability-away").textContent).toBe("CHC –");
		expect(within(slot).getByTestId("slot-win-probability-home").textContent).toBe("MIA –");
		expect(within(slot).getAllByTestId("hidden-score")).toHaveLength(2);
		expect(within(slot).getByText("Hidden with scores")).toBeInTheDocument();
		expect(within(slot).queryByTestId("slot-win-probability-chart")).toBeNull();
		expect(slot.textContent).not.toContain("%");
	});

	it("S108 AC 3 hidden final: both names stay and Hidden with scores stands where the line was", async () =>
	{
		renderSlot(withLine(GAMES.final, [50, 81]), "winProbability", true);
		// The occupant loads lazily (ADR-026): wait for it.
		await screen.findByTestId("slot-win-probability");
		const slot = screen.getByTestId("game-row-slot");
		expect(within(slot).getByTestId("slot-win-probability-away").textContent).toBe("SF");
		expect(within(slot).getByTestId("slot-win-probability-home").textContent).toBe("NYM");
		expect(within(slot).getByText("Hidden with scores")).toBeInTheDocument();
		expect(within(slot).queryByTestId("slot-win-probability-chart")).toBeNull();
	});

	it("S108 AC 3 hidden module: with Hide Scores on, the scoreboard row hands it to the occupant, so each chance reads –", async () =>
	{
		vi.stubGlobal("fetch", vi.fn(async () =>
		{
			throw new Error("offline");
		}));
		await setGameRowSlot("winProbability");
		await setHideScores(true);
		render(
			<MantineProvider>
				<MemoryRouter>
					<ScoreboardModule game={withLine(GAMES.live, [50, 22])} />
				</MemoryRouter>
			</MantineProvider>,
		);
		// The occupant loads lazily (ADR-026): wait for it.
		await screen.findByTestId("slot-win-probability");
		const slot = screen.getByTestId("game-row-slot");
		expect(within(slot).getByTestId("slot-win-probability-away").textContent).toBe("CHC –");
		expect(within(slot).getByTestId("slot-win-probability-home").textContent).toBe("MIA –");
		expect(within(slot).getByText("Hidden with scores")).toBeInTheDocument();
		expect(slot.textContent).not.toContain("%");
	});

	it("S108 AC 3 null final: a final with no line shows its pitchers of record (Status instead)", () =>
	{
		renderSlot({
			...GAMES.final,
			winProbability: null,
		}, "winProbability");
		expect(screen.getByTestId("game-row-slot")).toHaveAttribute("data-occupant", "pitchersOfRecord");
		expect(within(screen.getByTestId("slot-pitchers")).getByText("W: A. Molina")).toBeInTheDocument();
		cleanup();
		// A row cached before S161 has no winProbability key at all: the same fallback.
		const { winProbability: _absent, ...cached } = GAMES.final;
		renderSlot(cached, "winProbability");
		expect(screen.getByTestId("game-row-slot")).toHaveAttribute("data-occupant", "pitchersOfRecord");
	});

	it("S108 AC 3 null live: a live game with no line shows its count (Status instead)", () =>
	{
		renderSlot({
			...GAMES.live,
			winProbability: null,
		}, "winProbability");
		expect(screen.getByTestId("game-row-slot")).toHaveAttribute("data-occupant", "count");
		expect(within(screen.getByTestId("slot-count")).getByText("2-2, 2 out")).toBeInTheDocument();
	});
});

describe("Game-Row Slot setting (S67)", () =>
{
	/** The scoreboard for `games` beside the Settings page, signed in; returns the account's PUTs and stored document. */
	function renderScoreboardAndSettings(games: ScoreboardGame[])
	{
		const account = {
			stored: DEFAULT_SETTINGS,
			puts: [] as AccountSettings[],
		};
		vi.stubGlobal("fetch", vi.fn(async (request: Request) =>
		{
			const { pathname } = new URL(request.url);
			if (pathname === "/api/v1/me") return jsonResponse(DEV_ACCOUNT);
			if (pathname.startsWith("/api/v1/me/download")) return jsonResponse({
				error: "not_found",
			}, 404);
			// The day digest (S71) is asked beside the schedule; these tests answer it with none.
			if (pathname === "/api/v1/digest") return jsonResponse({
				date: "2026-09-05",
				items: [],
			});
			if (pathname === "/api/v1/schedule") return jsonResponse({
				...SCHEDULE,
				games,
				fetchedAt: "2026-09-05T20:57:20.000Z",
				windowMode: "cache",
				version: 1,
				lastChangedAt: "2026-09-05T20:57:20.000Z",
			});
			if (request.method === "PUT")
			{
				const body = await request.json() as AccountSettings;
				account.puts.push(body);
				if (body.version > account.stored.version) account.stored = body;
			}
			return jsonResponse(account.stored);
		}));
		setSessionToken(DEV_SIGN_IN_TOKEN);
		render(
			<MantineProvider>
				<QueryClientProvider client={createQueryClient()}>
					<SessionProvider>
						<SettingsSync />
						<MemoryRouter initialEntries={["/games/2026-09-05"]}>
							<Routes>
								<Route path="/games/:date" element={<ScoreboardPage variant="mobile" />} />
							</Routes>
						</MemoryRouter>
						<SettingsPage variant="mobile" />
					</SessionProvider>
				</QueryClientProvider>
			</MantineProvider>,
		);
		return account;
	}

	it("S108 AC 1: Win Probability is offered third, labeled as the Settings frame lists it; choosing it re-renders the mounted scoreboard and saves to the account", async () =>
	{
		const account = renderScoreboardAndSettings([withLine(GAMES.final, [50, 60, 72])]);
		expect(await screen.findByTestId("game-row-slot")).toHaveAttribute("data-occupant", "pitchersOfRecord");
		const group = within(screen.getByRole("radiogroup", {
			name: "Game-Row Slot",
		}));
		expect(group.getAllByRole("radio").map((r) => r.getAttribute("value"))).toEqual(["status", "roomMenu", "winProbability"]);
		expect(group.getAllByRole("radio").map((r) => r.closest(".mantine-Radio-root")?.textContent)).toEqual(["Status", "Room Menu", "Win Probability"]);
		await userEvent.click(group.getByRole("radio", {
			name: "Win Probability",
		}));
		expect(screen.getByTestId("game-row-slot")).toHaveAttribute("data-occupant", "winProbability");
		await waitFor(() => expect(account.puts.at(-1)?.gameRowSlot).toBe("winProbability"));
		expect(account.stored.gameRowSlot).toBe("winProbability");
	});

	it("setting: Status (default), Room Menu and Win Probability; choosing Room Menu re-renders the mounted scoreboard and saves to the account", async () =>
	{
		const account = renderScoreboardAndSettings([GAMES.final]);
		const slot = await screen.findByTestId("game-row-slot");
		expect(slot).toHaveAttribute("data-occupant", "pitchersOfRecord");

		const group = within(screen.getByRole("radiogroup", {
			name: "Game-Row Slot",
		}));
		expect(group.getAllByRole("radio").map((r) => r.getAttribute("value"))).toEqual(["status", "roomMenu", "winProbability"]);
		expect(group.getByRole("radio", {
			name: "Status",
		})).toBeChecked();

		await userEvent.click(group.getByRole("radio", {
			name: "Room Menu",
		}));
		expect(screen.getByTestId("game-row-slot")).toHaveAttribute("data-occupant", "roomMenu");
		await waitFor(() => expect(account.puts.at(-1)?.gameRowSlot).toBe("roomMenu"));
		expect(account.stored.gameRowSlot).toBe("roomMenu");
	});
});

/** A game with every optional part MLB may leave out, at `codedGameState`. */
function sparse(codedGameState: string): ScoreboardGame
{
	return {
		...GAMES.final,
		gamePk: 9,
		startTime: undefined,
		status: {
			...GAMES.final.status,
			codedGameState,
		},
		teams: {
			away: {
				...GAMES.final.teams.away,
				record: null,
			},
			home: {
				...GAMES.final.teams.home,
				record: null,
			},
		},
		venue: null,
		linescore: null,
		probablePitchers: {
			away: null,
			// No `pitchHand` on purpose: a schedule row stored before S171 lacks the field (the `undefined` case).
			home: {
				id: 1,
				fullName: "Pat Unknown",
				wins: null,
				losses: null,
				era: null,
			},
		},
		decisions: null,
		live: null,
	};
}

function renderModule(game: ScoreboardGame)
{
	return render(
		<MantineProvider>
			<MemoryRouter>
				<ScoreboardModule game={game} />
			</MemoryRouter>
		</MantineProvider>,
	);
}

describe("sparse data (S66 module, S67 slot)", () =>
{
	it("sparse: a live game with no linescore or live moment reads LIVE, dashes for R·H·E, no count and no AB / P", () =>
	{
		renderModule(sparse("I"));
		expect(screen.getByText("LIVE")).toBeInTheDocument();
		expect(screen.getAllByTestId("runs").map((c) => c.textContent)).toEqual(["–", "–"]);
		expect(screen.queryByText(/out$/)).toBeNull();
		expect(screen.queryByText(/^AB:/)).toBeNull();
	});

	it("sparse: a final with no records or decisions shows abbreviations alone and an empty slot", () =>
	{
		renderModule(sparse("F"));
		expect(screen.getByText("SF")).toBeInTheDocument();
		expect(screen.getByTestId("slot-pitchers")).toBeEmptyDOMElement();
	});

	it("sparse: a scheduled game with no start time, venue, records or one probable (TBD in the row's body)", () =>
	{
		renderModule(sparse("S"));
		const module = within(screen.getByTestId("scoreboard-module"));
		expect(module.queryByText(/PM|AM/)).toBeNull();
		expect(module.getByText("TBD")).toBeInTheDocument();
		expect(module.getByText("P. Unknown")).toBeInTheDocument();
		expect(module.queryAllByText(/\(\.\d{3}\)/)).toHaveLength(0);
	});
});

describe("the whole module is the game link (owner, 2026-11-12: \"the entire game card should be clickable in the games list\")", () =>
{
	function renderModule(game: ScoreboardGame)
	{
		render(
			<MantineProvider>
				<MemoryRouter>
					<ScoreboardModule game={game} />
				</MemoryRouter>
			</MantineProvider>,
		);
		return screen.getByTestId("scoreboard-module");
	}

	it("the game link's box is stretched over the card, which is its positioning box and lifts on hover", () =>
	{
		const card = renderModule(GAMES.final);
		const link = within(card).getByRole("link", {
			name: /at/,
		});
		expect(link).toHaveAttribute("href", `/game/${GAMES.final.gamePk}`);
		// `.bt-card-link::after` covers its nearest positioned ancestor: the card, padding and slot included.
		expect(link).toHaveClass("bt-card-link");
		expect(card.style.position).toBe("relative");
		expect(card).toHaveClass("bt-card");
		// The slot is not positioned, so the stretched link sits over it and a press on it opens the game.
		expect(within(card).getByTestId("game-row-slot").style.position).toBe("");
		// One link per card while the slot shows Status: nothing nested, nothing competing.
		expect(within(card).getAllByRole("link")).toHaveLength(1);
	});

	it("Room Menu links stay their own links, raised above the card's link", () =>
	{
		render(
			<MantineProvider>
				<MemoryRouter>
					<GameRowSlot game={GAMES.final} setting="roomMenu" />
				</MemoryRouter>
			</MantineProvider>,
		);
		const links = within(screen.getByTestId("slot-room-menu")).getAllByRole("link");
		expect(links.length).toBeGreaterThan(0);
		for (const link of links) expect(link).toHaveClass("bt-above-card-link");
	});
});
