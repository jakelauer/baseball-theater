import type { AtBat } from "@bt/domain/plays";
import { batterLine, pitcherLine } from "@bt/domain/live";
import { gamePersonIds, playerHeadshotUrl } from "@bt/domain/player-links";
import {
	Box, Group, Paper, Text,
} from "@mantine/core";
import { useState } from "react";
import { useOnline } from "../../pwa/offline.js";
import { PlayerLink } from "../PlayerLink.js";

/** "R" → "RHP", "L" → "LHB": the hand as the frames write it, or nothing when MLB didn't say. */
function hand(side: string | null, role: "P" | "B"): string | null
{
	return side ? `${side}H${role}` : null;
}

/** A non-breaking space: game-rooms A9 keeps "94 P" and the count's parenthesis whole, so the count breaks only before "(". */
const NBSP = "\u00a0";

/** The headshot's circle, as A9's matchup cards draw it. */
const HEADSHOT_PX = 40;

/**
 * A player's headshot (S267): MLB's photo from its image server (`playerHeadshotUrl`), loaded by the fan's
 * browser, with the player's name as its alt text. The slot is always the circle's size, so a card keeps
 * its height whatever happens to the image; the image itself is left out, never drawn broken, when the id
 * can't be used (MLB left the player out, id 0), the browser is offline, or it fails to load (its `error`
 * event). BT builds the address itself, so a change on MLB's side shows only as that failure (owner,
 * 2026-11-29, A9-Q9). Mounted with the player's id as its key, so a new player starts with a fresh try.
 */
function Headshot({ personId, name }: { personId: number;
	name: string; })
{
	const online = useOnline();
	const [failed, setFailed] = useState(false);
	const src = playerHeadshotUrl(personId);
	return (
		<Box data-testid="headshot" style={{
			width: HEADSHOT_PX,
			height: HEADSHOT_PX,
			flex: `0 0 ${HEADSHOT_PX}px`,
		}}
		>
			{src && online && !failed
				? (
					<img
						src={src}
						alt={name}
						width={HEADSHOT_PX}
						height={HEADSHOT_PX}
						loading="lazy"
						onError={() => setFailed(true)}
						style={{
							display: "block",
							borderRadius: "50%",
							objectFit: "cover",
						}}
					/>
				)
				: null}
		</Box>
	);
}

/**
 * One player card, game-rooms A9's `matchup-cards` (S267): a full-bleed band reading PITCHER or BATTER in
 * caps on Raised current, then the name at full width, then the detail line (hand and the game line), with
 * the headshot beside it when `headshots` is on; the card on Raised and its text in Light, as A9 draws them.
 * Bordered in Light; the border is an inset outline, so the band reaches the card's edges (full bleed) and
 * the outline is drawn over it. A column that grows to the row's height, so the two cards are always one
 * height. The name and the detail line may break anywhere as a last resort (a one-word name, or a count
 * like "(105 S / 100 B)" wider than a phone's card), so the card's `overflow: hidden` never clips them. The
 * name opens the player's stats page (S209, `PlayerLink`).
 */
function Card({
	role, personId, roster, name, detail, headshots,
}: { role: "Pitcher" | "Batter";
	personId: number;
	/** Every player the plays name (`gamePersonIds`): the cards' one profiles request (S209 AC 10). */
	roster: readonly number[];
	name: string;
	detail: string;
	headshots: boolean; })
{
	// Beside the headshot the line shrinks to the space left (minWidth 0) rather than pushing past the card.
	const line = (
		<Text data-testid="card-detail" fz={12} c="var(--bt-light)" style={{
			flex: 1,
			minWidth: 0,
			overflowWrap: "anywhere",
		}}
		>
			{detail}
		</Text>
	);
	return (
		<Paper
			data-testid={`card-${role.toLowerCase()}`}
			radius="md"
			style={{
				flex: 1,
				minWidth: 0,
				display: "flex",
				flexDirection: "column",
				overflow: "hidden",
				background: "var(--bt-raised)",
				outline: "1px solid var(--bt-light)",
				outlineOffset: -1,
			}}
		>
			<Box data-testid="card-band" px={14} py={6} style={{
				background: "var(--bt-raised-current)",
			}}
			>
				<Text fz={11} fw={700} c="var(--bt-accent)">{role.toUpperCase()}</Text>
			</Box>
			<Box px={14} pt={10} pb={12}>
				<Text data-testid="card-name" fz={15} fw={700} style={{
					overflowWrap: "anywhere",
				}}
				><PlayerLink personId={personId} roster={roster} inherit>{name}</PlayerLink></Text>
				{headshots
					? (
						<Group gap={12} wrap="nowrap" align="center" mt={8}>
							<Headshot key={personId} personId={personId} name={name} />
							{line}
						</Group>
					)
					: line}
			</Box>
		</Paper>
	);
}

/**
 * The pitcher and batter cards for one at-bat (S64; S267 game-rooms A9's `matchup-cards`): hand and the line
 * so far — "RHP · 94 P (61 S / 33 B)", "RHB · 0-1, HR, 1 RBI". The one card component: Live renders it for
 * the current at-bat with `headshots` on and Plays (S41) for any expanded at-bat with them off (A9: the
 * pitch view's `Headshots` property, off in Plays "to fit beside the sidebar"). Totals run through `atBat`
 * only (`pitcherLine` / `batterLine` in packages/domain), so an early at-bat spoils nothing (owner,
 * 2026-10-19). The two cards stretch to the taller one's height (owner, 2026-11-29: "The different card
 * heights in the second one is a problem.").
 */
export function MatchupCards({
	plays, atBat, headshots = false,
}: { plays: readonly AtBat[];
	atBat: AtBat;
	/** Draw each player's headshot beside the detail line: on in Live, off (the default) in Plays (S267). */
	headshots?: boolean; })
{
	const {
		batter, pitcher, batSide, pitchHand,
	} = atBat.matchup;
	const through = atBat.about.atBatIndex;
	const p = pitcherLine(plays, pitcher.id, through);
	const b = batterLine(plays, batter.id, through);
	const batting = [
		`${b.hits}-${b.atBats}`,
		b.homeRuns > 0 ? (b.homeRuns === 1 ? "HR" : `${b.homeRuns} HR`) : null,
		b.rbi > 0 ? `${b.rbi} RBI` : null,
	].filter(Boolean).join(", ");
	const count = `${p.pitches}${NBSP}P (${p.strikes}${NBSP}S${NBSP}/${NBSP}${p.balls}${NBSP}B)`;
	const roster = gamePersonIds({
		plays,
	});
	return (
		<Group gap={10} wrap="nowrap" align="stretch" data-testid="matchup-cards">
			<Card
				role="Pitcher"
				personId={pitcher.id}
				roster={roster}
				name={pitcher.fullName}
				detail={[hand(pitchHand, "P"), count].filter(Boolean).join(" · ")}
				headshots={headshots}
			/>
			<Card
				role="Batter"
				personId={batter.id}
				roster={roster}
				name={batter.fullName}
				detail={[hand(batSide, "B"), batting].filter(Boolean).join(" · ")}
				headshots={headshots}
			/>
		</Group>
	);
}
