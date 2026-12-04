/**
 * A double of BT's Patreon campaign members (S298 AC 3) for tests: it answers each read from a list of hand-written
 * answers, never the network and never a real member's data. It exists so the snapshot job (S298 AC 5) can be driven
 * through paging, 429s, 5xx and refusals on a fake clock; `asked` records each cursor asked for, so a test can see a
 * tick that asked nothing. Answers are keyed by cursor (`null` for the first page), and each key may hold a queue: the
 * first read of a key takes its first answer, and its last answer repeats. Its credentials fingerprint is a hand-written
 * string a test may set, so a test can stand for a corrected token.
 */
import type { PatreonCampaignMembers, PatreonMembersAnswer } from "@bt/ports";

export class FixturePatreonCampaignMembers implements PatreonCampaignMembers
{
	readonly asked: (string | null)[] = [];
	private readonly answers: Map<string | null, PatreonMembersAnswer[]>;

	constructor(answers: readonly (readonly [string | null, PatreonMembersAnswer | readonly PatreonMembersAnswer[]])[], private readonly fingerprint = "hand-written-credentials")
	{
		this.answers = new Map(answers.map(([cursor, answer]) => [cursor, Array.isArray(answer) ? [...answer] : [answer as PatreonMembersAnswer]]));
	}

	async readPage(cursor: string | null): Promise<PatreonMembersAnswer>
	{
		this.asked.push(cursor);
		const queue = this.answers.get(cursor);
		if (!queue || queue.length === 0) throw new Error(`the hand-written Patreon answers hold nothing for cursor ${String(cursor)}`);
		return structuredClone(queue.length > 1 ? queue.shift()! : queue[0]!);
	}

	async credentialsFingerprint(): Promise<string>
	{
		return this.fingerprint;
	}
}
