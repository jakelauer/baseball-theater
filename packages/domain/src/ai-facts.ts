/**
 * The rules checker of S176's verification loop (AC 6.2): before a second model reads a draft, one pure function pulls
 * every number, player name, team, inning and count out of it and names each one the fact pack doesn't hold, as an
 * error the writer can act on (`"Says 4 RBI; the facts give 3 for Judge"`). It checks only what rules can check; the
 * fact-checker agent judges the claims they can't (`the go-ahead hit`). Its errors go back to the writer word for word.
 */
import { MLB_TEAMS } from "./teams.js";

/** A team as a fact pack names it. */
export interface AiFactTeam
{
	/** The club name, as BT shows it ("Yankees"). */
	name: string;
	/** The city and club ("New York Yankees"). */
	fullName?: string;
	abbreviation?: string;
}

/** A player in the facts. */
export interface AiFactPlayer
{
	/** Full name ("Aaron Judge"). */
	name: string;
	team?: string;
}

/** One stat line the facts give a player: `4` `RBI` for `Aaron Judge`. */
export interface AiFactStat
{
	player: string;
	/** The word a draft puts after the number ("RBI", "hits", "strikeouts"). */
	label: string;
	value: number;
}

/**
 * The JSON fact pack BT computes for one item (S176 AC 6.1), the writer's only source. The named fields are what the
 * rules checker reads; a job adds whatever else its writer needs, and every number anywhere in the pack counts as one
 * the facts hold.
 */
export interface AiFactPack
{
	teams: AiFactTeam[];
	players: AiFactPlayer[];
	stats?: AiFactStat[];
	/** Every score the game passed through, `"<a>-<b>"` (either order is accepted). */
	scores?: string[];
	/** The innings the facts reach. */
	innings?: number[];
	/** Every ball-strike count that happened, `"<balls>-<strikes>"`. */
	counts?: string[];
	/** Other proper names a draft may use: the ballpark, an award, a manager. */
	names?: string[];
	[extra: string]: unknown;
}

const SPELLED = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
	"fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"];
const ORDINALS = ["", "first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh", "twelfth", "thirteenth",
	"fourteenth", "fifteenth", "sixteenth", "seventeenth", "eighteenth", "nineteenth", "twentieth"];
/** Capitalised words that open a sentence or clause without naming anyone, dropped from the front of a name run. */
const LEAD_WORDS = new Set(["The", "A", "An", "In", "On", "At", "Then", "With", "After", "Before", "But", "And", "When", "While", "His", "Her", "Their", "It",
	"That", "This", "By", "For", "From", "Of", "As", "So", "Yet", "Still", "Later", "Earlier"]);

/** Every number the pack holds, at any depth, numeric or written inside a string. */
function packNumbers(value: unknown, into: Set<number>): Set<number>
{
	if (typeof value === "number") into.add(value);
	else if (typeof value === "string") for (const m of value.matchAll(/\d+(?:\.\d+)?/g)) into.add(Number(m[0]));
	else if (Array.isArray(value)) for (const v of value) packNumbers(v, into);
	else if (value !== null && typeof value === "object") for (const v of Object.values(value)) packNumbers(v, into);
	return into;
}

/** A label compared loosely: lower case, a plural `s` dropped ("hits" is "hit", "RBIs" is "rbi"). */
function labelKey(label: string): string
{
	const lower = label.toLowerCase();
	return lower.length > 3 && lower.endsWith("s") ? lower.slice(0, -1) : lower;
}

/** The player's last name, the short form a draft and an error use. */
function lastName(name: string): string
{
	return name.trim().split(/\s+/).at(-1) ?? name;
}

/** Whether `name` (a full name, a last name or a team) is written in `text` as whole words. */
function mentions(text: string, name: string): boolean
{
	const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
	return new RegExp(`(^|[^A-Za-z])${escaped}($|[^A-Za-z])`).test(text);
}

/** The inning an ordinal names: `7th` and `seventh` are 7; null for anything else. */
function ordinalNumber(word: string): number | null
{
	const digits = /^(\d{1,2})(?:st|nd|rd|th)$/i.exec(word);
	if (digits) return Number(digits[1]);
	const spelled = ORDINALS.indexOf(word.toLowerCase());
	return spelled > 0 ? spelled : null;
}

const ORDINAL = `(\\d{1,2}(?:st|nd|rd|th)|${ORDINALS.slice(1).join("|")})`;
/** An inning: `top of the 7th`, `in the seventh`, `7th inning`; the ordinal is group 1 or 2. */
const INNING = new RegExp(`\\b(?:(?:top|bottom|middle|end) of the|in the) ${ORDINAL}(?= inning\\b|[,.;:!?]|\\s+(?:when|as|after|with|on|and|to)\\b|$)|\\b${ORDINAL} inning\\b`, "gi");
/** A count: `3-2 count`, `on a 1-2 pitch`. */
const COUNT = /\b([0-3])-([0-2])\s+(?:count|pitch)\b/gi;
/** A score (any pair left once counts are taken): `5-3`. */
const SCORE = /\b(\d{1,2})-(\d{1,2})\b/g;
const NUMBER = new RegExp(`\\b(\\d+(?:\\.\\d+)?|${SPELLED.join("|")})\\b(?:\\s+([A-Za-z]+))?`, "gi");

/**
 * Every claim in `output` the rules can check that `facts` doesn't hold (S176 AC 6.2), as specific errors, in the
 * order found; empty when the draft is clean. It checks counts (`3-2`), scores (`5-3`), innings (`7th`, `seventh`,
 * `top of the 7th`), numbers (digits and spelled-out numbers up to twenty, a number before a stat label checked against
 * that stat for the player the sentence names), MLB teams not in the game, and runs of capitalised words naming no
 * player, team or other name the facts give.
 */
export function checkFactsByRule(output: string, facts: AiFactPack): string[]
{
	const errors: string[] = [];
	const add = (error: string) =>
	{
		if (!errors.includes(error)) errors.push(error);
	};
	const numbers = packNumbers(facts, new Set());
	const counts = new Set(facts.counts ?? []);
	const scores = new Set(facts.scores ?? []);
	const innings = new Set(facts.innings ?? []);
	const teamNames = facts.teams.flatMap((t) => [t.name, t.fullName, t.abbreviation].filter((n): n is string => !!n));
	const known = [...teamNames, ...facts.players.map((p) => p.name), ...facts.names ?? []];

	for (const sentence of output.split(/(?<=[.!?])\s+/))
	{
		let rest = sentence;
		const take = (match: string) =>
		{
			rest = rest.replace(match, " ".repeat(match.length));
		};
		for (const m of sentence.matchAll(COUNT))
		{
			const count = `${m[1]}-${m[2]}`;
			if (!counts.has(count)) add(`Says a ${count} count; the facts have no ${count} count`);
			take(m[0]);
		}
		for (const m of rest.matchAll(SCORE))
		{
			const score = `${m[1]}-${m[2]}`;
			if (!scores.has(score) && !scores.has(`${m[2]}-${m[1]}`)) add(`Says ${score}; the facts give no ${score} score`);
			take(m[0]);
		}
		for (const m of rest.matchAll(INNING))
		{
			const inning = ordinalNumber(m[1] ?? m[2] ?? "");
			if (inning !== null && !innings.has(inning)) add(`Says the ${m[1] ?? m[2]} inning; the facts reach no inning ${inning}`);
			take(m[0]);
		}
		const players = facts.players.filter((p) => mentions(sentence, p.name) || mentions(sentence, lastName(p.name)));
		for (const m of rest.matchAll(NUMBER))
		{
			const word = m[1]!;
			const n = /^\d/.test(word) ? Number(word) : SPELLED.indexOf(word.toLowerCase());
			const label = m[2];
			const stats = label ? (facts.stats ?? []).filter((s) => labelKey(s.label) === labelKey(label) && players.some((p) => p.name === s.player)) : [];
			if (stats.length > 0)
			{
				if (!stats.some((s) => s.value === n)) add(`Says ${n} ${label}; the facts give ${stats.map((s) => `${s.value} for ${lastName(s.player)}`).join(" and ")}`);
			}
			else if (!numbers.has(n))
			{
				add(`Says ${n}${label ? ` ${label}` : ""}; the facts hold no ${n}`);
			}
		}
		for (const team of MLB_TEAMS)
		{
			const named = [team.fullName, team.name].find((n) => mentions(rest, n));
			if (!named) continue;
			if (!teamNames.some((n) => n === team.name || n === team.fullName || n === team.abbreviation))
			{
				add(`Names the ${team.name}; the facts' teams are the ${facts.teams.map((t) => t.name).join(" and the ")}`);
			}
			take(named);
		}
		for (const m of rest.matchAll(/\b[A-Z][A-Za-z'.-]*(?:\s+[A-Z][A-Za-z'.-]*)+/g))
		{
			const words = m[0].replace(/'s\b/g, "").split(/\s+/);
			while (words.length > 0 && LEAD_WORDS.has(words[0]!)) words.shift();
			if (words.length < 2) continue;
			const name = words.join(" ");
			if (!known.some((k) => name.includes(k) || k.includes(name))) add(`Names ${name}; the facts hold no such player or team`);
		}
	}
	return errors;
}
