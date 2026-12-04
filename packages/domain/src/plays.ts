export type PitchKinematics = {
	pX: number;
	pZ: number;
	x0: number;
	y0: number;
	z0: number;
	vx0: number;
	vy0: number;
	vz0: number;
	ax: number;
	ay: number;
	az: number;
	pfxX: number;
	pfxZ: number;
};

export type PitchBreaks = {
	breakAngle: number;
	breakLength: number;
	spinRate: number;
	/** Horizontal movement in inches, MLB's sign (S63); `null` when MLB sent none. */
	breakHorizontal?: number | null;
	/** Vertical movement in inches including gravity, MLB's sign (S63); `null` when MLB sent none. */
	breakVertical?: number | null;
};

export type PitchData = {
	startSpeed: number;
	endSpeed: number;
	strikeZoneTop: number;
	strikeZoneBottom: number;
	zone: number | null;
	plateTime: number | null;
	extension: number | null;
	coordinates: PitchKinematics;
	breaks: PitchBreaks | null;
};

export type HitData = {
	launchSpeed: number;
	launchAngle: number;
	totalDistance: number;
	trajectory: string;
	coordinates: { coordX: number;
		coordY: number };
};

export type PitchEvent = {
	pitchNumber: number;
	playId: string;
	startTime: string;
	/**
	 * When the live feed says the pitch ended (its play event's `endTime`); Savant's arrival times are read beside it (S103).
	 * Absent where MLB sent none, and on older recordings.
	 */
	endTime?: string;
	details: {
		call: string | null;
		callDescription: string | null;
		type: string | null;
		typeDescription: string | null;
		isBall: boolean;
		isStrike: boolean;
		isInPlay: boolean;
		ballColor: string | null;
	};
	count: { balls: number;
		strikes: number;
		outs: number };
	pitchData: PitchData | null;
	hitData: HitData | null;
};

/**
 * A call challenged during the at-bat (S95; the live feed's `reviewDetails`, on the play or on
 * one of its events): who challenged it, whether it was overturned, and the challenged pitch's
 * `playId` when the review sits on a pitch (null when it sits on the play as a whole).
 */
export type AtBatChallenge = {
	teamId: number;
	overturned: boolean;
	playId: string | null;
};

/**
 * A run that scored during an at-bat rather than on its result (S266): a wild pitch, a passed ball, a steal of home, a
 * balk. Game-rooms A9 (## Rules, **Runs**) draws it as its own play row, `Wild Pitch` with MLB's description, the
 * pitcher, the outs and the score, on the owner's answer (2026-11-29): *"Its own row (Recommended)"*. S203 builds that
 * row from this.
 *
 * The keep rule (applied by `mapActions` in `functions/src/mappers/live.ts`, which `mapAtBat` calls with the score
 * before the at-bat that `mapPlays` carries): a non-pitch play event of the at-bat is kept when it carries both scores
 * and either MLB marks it `isScoringPlay` or one of its scores is above the running score just before it: the previous
 * kept action's in the same at-bat, else the `result` score of the nearest earlier at-bat whose result has both
 * scores, else 0–0. The last event that rule would keep is dropped when it is the at-bat's last non-pitch event whose
 * `event` is the at-bat's own `result.event` (a walk-off wild pitch), since the at-bat's row already shows it, even when
 * other events follow it (B794).
 */
export type AtBatAction = {
	/** The event's place among the at-bat's play events (MLB's `index`), pitches included. */
	index: number;
	/**
	 * MLB's id for the action event: its `actionPlayId`, else its `playId`, else null. Every recorded action carries
	 * `actionPlayId` or no id at all; it is not a pitch's `playId`, and no one has checked whether Savant serves a video
	 * for it.
	 */
	actionPlayId: string | null;
	/** MLB's name for the event (`Wild Pitch`). */
	event: string;
	/** MLB's code for the event (`wild_pitch`). */
	eventType: string;
	/** MLB's sentence for the event, as sent. */
	description: string;
	/** The away team's score after the event; an event without both scores is never kept. */
	awayScore: number;
	/** The home team's score after the event; an event without both scores is never kept. */
	homeScore: number;
	/** The outs when the event happened, or null when MLB sent no count for it. */
	outs: number | null;
};

/**
 * A ball or strike MLB called without a pitch (S292): the pitch clock's and the batter timeout's automatic calls, sent as
 * a play event between the pitches (`type: "no_pitch"`, `isPitch: false`) with its call (`details.isStrike` or
 * `details.isBall`) and the count after it. MLB's automatic strikes (`A`, `AB`, `AC`) and balls (`V`, `VB`, `VC`, `VP`,
 * `VS`) all carry one of the two flags; a `no_pitch` event with neither (`N`, "No Pitch") is not one. Which events count
 * is decided once, by `isAutomaticCall` in `functions/src/mappers/live.ts`. Kept so each pitch is counted at the count
 * in force when it was thrown (`twoStrikePitches` in `pitch-type-facts.ts`; owner, 2026-12-01: "All pitches should be
 * counted as thrown at the count that is actually active at the time in the game.").
 */
export type AutomaticCall = {
	/** The event's place among the at-bat's play events (MLB's `index`), pitches included. */
	index: number;
	/**
	 * How many of the at-bat's pitches came before it. A stored pitch carries no MLB `index` (adding one would change every
	 * stored game's hash), so this is what places the call among `pitches` in MLB's order.
	 */
	pitchesBefore: number;
	/** MLB's call code (`AB`, `VP`, …), or "" when it sent none. */
	call: string;
	/** MLB's words for the call (`Automatic Strike - Batter Timeout Violation`), or "" when it sent none. */
	description: string;
	/** Whether MLB called a ball or a strike. */
	kind: "ball" | "strike";
	/** The count after the call, as MLB reports it. */
	count: { balls: number;
		strikes: number;
		outs: number };
};

export type AtBat = {
	about: {
		atBatIndex: number;
		halfInning: "top" | "bottom";
		inning: number;
		isComplete: boolean;
		isScoringPlay: boolean;
	};
	result: {
		event: string;
		description: string;
		eventType: string;
		isOut: boolean;
		rbi: number;
		/** The score after the play (S41), or null where MLB didn't say. */
		awayScore: number | null;
		homeScore: number | null;
	};
	matchup: {
		batter: { id: number;
			fullName: string };
		pitcher: { id: number;
			fullName: string };
		batSide: string | null;
		pitchHand: string | null;
	};
	count: { balls: number;
		strikes: number;
		outs: number };
	pitches: PitchEvent[];
	/** The challenge made during the at-bat (S95); absent when there was none, and on older recordings. */
	challenge?: AtBatChallenge;
	/**
	 * The runs that scored during the at-bat rather than on its result (S266), in their order within it; absent (never
	 * `[]`) when there were none, and on games stored before S266 until they are ingested again.
	 */
	actions?: AtBatAction[];
	/**
	 * The at-bat's automatic balls and strikes (S292; {@link AutomaticCall}), in MLB's order; absent (never `[]`) when
	 * there were none, so a game with none hashes as before, and on games stored before S292 until they are fetched again
	 * (the backfill's `--remap`), whose pitches are counted from pitches alone until then.
	 */
	automaticCalls?: AutomaticCall[];
};
