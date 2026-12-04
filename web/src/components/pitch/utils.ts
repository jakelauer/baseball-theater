import type { PitchOutcome } from "@bt/domain/pitch-outcome";
import type { PitchEvent } from "@bt/domain/plays";
import { pitchOutcome } from "@bt/domain/pitch-outcome";

/** Theme role per pitch outcome — the pitch tokens in `styles.css` (VISUAL-DESIGN §3). */
const PITCH_OUTCOME_COLOR: Record<PitchOutcome, string> = {
	ball: "var(--bt-pitch-ball)",
	strike: "var(--bt-pitch-strike)",
	inPlay: "var(--bt-pitch-in-play)",
};

/**
 * How strongly a pitch other than the chosen one is drawn while one is chosen: in the pitch list, in the zone's dots
 * and in its canvas flights alike (game-rooms A9: choosing a pitch "dims the other pitches, in the list and in the
 * zone"; A9 sets no value, so the zone's faint flights' 0.55 stands for all three, S204).
 */
export const DIMMED_OPACITY = 0.55;

/** Dot color for a pitch. The outcome is decided once in `@bt/domain`; this only picks the token. */
export function pitchDotColor(pitch: PitchEvent): string
{
	return PITCH_OUTCOME_COLOR[pitchOutcome(pitch)];
}

/**
 * A speed as shown everywhere a pitch appears — zone tooltip, trajectory header, pitch
 * sequence — "98.1 MPH", as game-rooms A9's `pitch-accordion-row` writes it under the pitch type
 * (S64; S204; one format, ADR-025).
 */
export function speedLabel(mph: number): string
{
	return `${mph.toFixed(1)} MPH`;
}

/**
 * Scene points as an SVG `points` attribute, one decimal each. The zone and the flight
 * charts both draw polylines through it (one helper, ADR-025; was a copy in each).
 */
export function svgPoints(points: readonly { x: number;
	y: number }[]): string
{
	return points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
}
