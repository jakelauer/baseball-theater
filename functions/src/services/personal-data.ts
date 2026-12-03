import type {
	ExportStore, Mailer, PatreonSnapshotRepository, PersonalDataStore, SettingsRepository, UserRepository,
} from "@bt/ports";

/**
 * The personal data inventory in code (ADR-028). Each name is that store's row
 * in ADR-028's inventory table, verbatim (the S76 grader compares them); a store
 * the table doesn't list is an ADR amendment for the owner, not a new name here.
 */
export const USERS_STORE = "BT database: users";
export const SETTINGS_STORE = "BT database: settings";
export const DOWNLOADS_STORE = "Cloud storage: data downloads";
export const MAIL_STORE = "Cloudflare Email";
/**
 * The Patreon members snapshot (S298): campaign members who ever paid, read once before the owner retires the tiers,
 * most of them not BT users. A BT user reaches their own row through the Patreon user id their account holds.
 */
export const PATREON_SNAPSHOT_STORE = "BT database: Patreon members snapshot";

/** What the registry needs from the app's dependencies; grows as stores are added (S50 Postgres swaps the adapters). */
export type PersonalDataDeps = {
	users: UserRepository;
	settings: SettingsRepository;
	/** Stored data downloads (S80). */
	downloads: ExportStore;
	/** What the mailer keeps of the download-ready emails it sent (S80). */
	mailer: Mailer;
	/** The Patreon members snapshot (S298), reached through the user's Patreon user id. */
	patreonSnapshot: PatreonSnapshotRepository;
};

/** The Patreon user id `uid`'s account holds, or null (none linked, or no such user). */
async function patreonUserIdOf(users: UserRepository, uid: string): Promise<string | null>
{
	return (await users.getByUid(uid))?.patreonUserId ?? null;
}

/**
 * Every place BT keeps personal data for these dependencies. Export and deletion
 * (S77) walk this list and nothing else, so a store that isn't returned here is
 * unreachable by both; the classification manifest (`data-classification.ts`)
 * fails the build when something personal names a store missing from it.
 *
 * The user repository is one store: its profile and its identity links are
 * deleted together, because a link without its profile would resolve to nobody.
 * The download store exports its records, not its files (see `ExportStore`).
 *
 * The Patreon snapshot (S298 AC 7) is keyed by Patreon user id, not uid: it reaches a user's row through the id their
 * account holds, so it relies on every deletion, the account's and a restore's re-deletion, running the users store
 * last (`deleteFromStores`, `account-deletion.ts`), whatever this list's order, while that id can still be read. A
 * user with no Patreon user id has nothing there.
 */
export function personalDataStores(deps: PersonalDataDeps): PersonalDataStore[]
{
	return [
		{
			name: USERS_STORE,
			exportFor: (uid) => deps.users.exportFor(uid),
			deleteFor: (uid) => deps.users.deleteFor(uid),
		},
		{
			name: SETTINGS_STORE,
			exportFor: (uid) => deps.settings.exportFor(uid),
			deleteFor: (uid) => deps.settings.deleteFor(uid),
		},
		{
			name: DOWNLOADS_STORE,
			exportFor: (uid) => deps.downloads.exportFor(uid),
			deleteFor: (uid) => deps.downloads.deleteFor(uid),
		},
		{
			name: MAIL_STORE,
			exportFor: (uid) => deps.mailer.exportFor(uid),
			deleteFor: (uid) => deps.mailer.deleteFor(uid),
		},
		{
			name: PATREON_SNAPSHOT_STORE,
			exportFor: async (uid) =>
			{
				const id = await patreonUserIdOf(deps.users, uid);
				return id === null ? null : deps.patreonSnapshot.find(id);
			},
			deleteFor: async (uid) =>
			{
				const id = await patreonUserIdOf(deps.users, uid);
				if (id !== null) await deps.patreonSnapshot.take(id);
			},
		},
	];
}
