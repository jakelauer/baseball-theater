/**
 * The one settings store (ADR-024): a Zustand store read with `useSettings()`
 * and written only through the named setters below. Settings live on the
 * account (ADR-027), so every setter saves to `PUT /api/v1/me/settings`; the
 * store is the in-memory copy views read, hydrated from the account after
 * sign-in and reset to the house defaults on sign-out (`SettingsSync`).
 *
 * A cached copy persists through `web/src/storage/` under `bt.settings`, which
 * is labeled personal there, so sign-out's `clearPersonalData()` removes it
 * (ADR-028). It only spares a reload from flashing the defaults; the account
 * stays the source of truth.
 *
 * One value here is not an account setting: the video quality last chosen (#416), kept in this
 * browser under its own non-personal key, `bt.videoQuality`, so it works signed in or out and
 * survives sign-out. It is left out of `bt.settings` and of `resetSettings`.
 */
import type { StatsProvider } from "@bt/domain/player-links";
import type {
	AccountSettings, GameRowSlot, OpensFirst, VideoPlayerMode,
} from "@bt/domain/settings";
import { DEFAULT_SETTINGS } from "@bt/domain/settings";
import { applyIfNewer } from "@bt/domain/versioning";
import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import {
	fetchSettings, saveSettings, SettingsRefused,
} from "../api/client.js";
import { readStored, writeStored } from "../storage/storage.js";

type SettingsState = { settings: AccountSettings;
	/** MLB's name for the quality last chosen in the player (`highBit`), or null before any choice (#416). */
	videoQuality: string | null; };

const settingsStore = create<SettingsState>()(persist(() => ({
	settings: DEFAULT_SETTINGS,
	videoQuality: readStored("bt.videoQuality"),
}), {
	name: "bt.settings",
	// Only the account's settings go in `bt.settings`; the video quality has its own key.
	partialize: (state) => ({
		settings: state.settings,
	}),
	storage: createJSONStorage(() => ({
		getItem: () => readStored("bt.settings"),
		setItem: (_name, value) => writeStored("bt.settings", value),
		removeItem: () => writeStored("bt.settings", null),
	})),
}));

/** The current settings; re-renders the caller when they change. */
export function useSettings(): AccountSettings
{
	return settingsStore((state) => state.settings);
}

/**
 * Whose settings the store holds, and a count bumped whenever that changes (S120). A read or save
 * answers for the account it was sent for; if the store has since been reset or moved to another
 * account, the answer is dropped, so one account's settings never land in another's store and are
 * never saved to it from there.
 */
let owner: string | null = null;
let generation = 0;

/** Keeps whichever copy is newer, so a slow server answer never rolls back a newer local change (ADR-022), unless the account changed meanwhile. */
function keepNewer(incoming: AccountSettings, sentIn: number): void
{
	if (sentIn !== generation) return;
	settingsStore.setState((state) => ({
		settings: applyIfNewer(state.settings, incoming),
	}));
}

/**
 * Applies a change locally at once (the UI updates without waiting), then saves
 * the whole document with the next version. A save that fails to answer keeps the
 * local change; the next hydrate from the account settles it. A save the account
 * refuses (`SettingsRefused`, S209) reads the account's copy back and puts it in
 * place outright, not through `keepNewer`: the refused copy carries the next
 * version, so it would otherwise win and every later save would carry it too.
 * It does so only while the store still holds that very copy (the same object):
 * once a later change, answer or re-read has replaced it, the account copy read
 * back may be older than what the store holds, and versions alone can't tell,
 * since a re-read or hydrate can move the store down and a later change then
 * reuses the refused copy's version.
 */
async function save(change: Partial<Omit<AccountSettings, "version">>): Promise<void>
{
	const current = settingsStore.getState().settings;
	const next: AccountSettings = {
		...current,
		...change,
		version: current.version + 1,
	};
	settingsStore.setState({
		settings: next,
	});
	const sentIn = generation;
	try
	{
		keepNewer(await saveSettings(next), sentIn);
	}
	catch (error)
	{
		// Offline or failing: the local copy stands until the account is read again.
		if (!(error instanceof SettingsRefused)) return;
		try
		{
			const account = await fetchSettings();
			if (sentIn === generation && settingsStore.getState().settings === next) settingsStore.setState({
				settings: account,
			});
		}
		catch
		{
			// The account can't be read either: the next hydrate settles it.
		}
	}
}

export function setFavoriteTeams(teamIds: number[]): Promise<void>
{
	return save({
		favoriteTeamIds: teamIds,
	});
}

export function setOpensFirst(room: OpensFirst): Promise<void>
{
	return save({
		opensFirst: room,
	});
}

/** What the scoreboard shows at the right of each game (S67): Status, Room Menu or Win Probability (S108). */
export function setGameRowSlot(slot: GameRowSlot): Promise<void>
{
	return save({
		gameRowSlot: slot,
	});
}

/** Fold games without a favorite team into slim bars on the scoreboard (S68). */
export function setCollapseNonFavorites(on: boolean): Promise<void>
{
	return save({
		collapseNonFavorites: on,
	});
}

/**
 * Turn Hide Scores on or off (S68). Views never read it back directly: they ask
 * `useScoresHidden`, which asks `shouldHideScores` (owner, 2026-10-21).
 */
export function setHideScores(on: boolean): Promise<void>
{
	return save({
		hideScores: on,
	});
}

/** Where videos play (S70): a dialog over the page, or a stage in the Videos room. */
export function setVideoPlayer(mode: VideoPlayerMode): Promise<void>
{
	return save({
		videoPlayer: mode,
	});
}

/**
 * The stats site a player's name opens (S209). Saved as chosen; links read it through
 * `effectiveStatsProvider`, so only a patron's choice takes effect, and the server refuses a
 * change to a site other than MLB.com for an account without a patron tier.
 */
export function setStatsProvider(provider: StatsProvider): Promise<void>
{
	return save({
		statsProvider: provider,
	});
}

/** The video quality last chosen in the player, or null before any choice (#416); the player passes it to `rememberedVideoQuality`. */
export function useVideoQuality(): string | null
{
	return settingsStore((state) => state.videoQuality);
}

/**
 * Records the reader's choice of video quality (#416), in this browser only (`bt.videoQuality`).
 * Called when they pick one in the player, never for a fallback; null forgets it.
 */
export function setVideoQuality(id: string | null): void
{
	writeStored("bt.videoQuality", id);
	settingsStore.setState({
		videoQuality: id,
	});
}

/**
 * Reads account `uid`'s settings into the store (after sign-in). When the store held another
 * account's, it goes back to the house defaults first, so nothing of theirs shows or is saved
 * while `uid`'s are read (S120). The first hydrate after a reload keeps the cached copy until the
 * account answers.
 */
export async function hydrateSettings(uid: string): Promise<void>
{
	if (owner !== null && owner !== uid) resetSettings();
	owner = uid;
	const sentIn = generation;
	const settings = await fetchSettings();
	if (sentIn !== generation) return;
	settingsStore.setState({
		settings,
	});
}

/** Back to the house defaults (on sign-out, or before another account's settings are read); answers still on their way are dropped. */
export function resetSettings(): void
{
	owner = null;
	generation++;
	settingsStore.setState({
		settings: DEFAULT_SETTINGS,
	});
}
