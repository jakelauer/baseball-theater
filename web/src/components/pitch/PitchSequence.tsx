import type { PitchEvent } from "@bt/domain/plays";
import { breakInches, zoneLabel } from "@bt/domain/live";
import { pitchCallLabel } from "@bt/domain/pitch-outcome";
import {
	Box, Group, Stack, Text, UnstyledButton,
} from "@mantine/core";
import { IconChevronDown, IconChevronUp } from "@tabler/icons-react";
import type { KeyboardEvent } from "react";
import {
	DIMMED_OPACITY, pitchDotColor, speedLabel,
} from "./utils.js";

/**
 * The detail of one pitch as label / value pairs, game-rooms A9's `pitch-accordion-row` (spin, break, release,
 * zone); a value MLB didn't send reads "—". The row adds the call as "Result detail".
 */
function pitchDetail(pitch: PitchEvent): { label: string;
	value: string }[]
{
	const data = pitch.pitchData;
	const breaks = breakInches(data?.breaks);
	const spin = data?.breaks?.spinRate;
	return [
		{
			label: "Spin rate",
			value: spin != null ? `${spin.toLocaleString("en-US", {
				maximumFractionDigits: 0,
			})} RPM` : "—",
		},
		{
			label: "Break",
			value: breaks ? `${breaks.horizontal} in (H) · ${breaks.vertical} in (V)` : "—",
		},
		{
			label: "Release point",
			value: data?.extension != null ? `${data.extension.toFixed(1)} ft` : "—",
		},
		{
			label: "Zone",
			value: zoneLabel(data?.zone) ?? "—",
		},
	];
}

/**
 * The pitch sequence (S64; game-rooms A9's `pitch-accordion-row`, S204): pitches newest first, each row the
 * pitch's number and type with its speed under it ("97.0 MPH") and the call on the right, the chosen one
 * expanded with its spin, break, release, zone and result as label and value rows at every pairing (A9
 * replaced S64's four-column grid at medium and desktop). While a pitch is chosen every other row is dimmed
 * (`data-dimmed`; A9: choosing one "dims the other pitches"); with none chosen none is. The one pitch-list
 * component, placed by `PitchView` in Plays and in Live. Selection belongs to the room, so a zone dot and a
 * row select the same pitch. Rows are buttons; Up / Down move the selection. Each row ends in the frames'
 * chevron, up on the open pitch and down on the rest (owner, 2026-11-04). Tapping the open pitch closes it, as
 * its up chevron says, so at most one is open and none may be (owner, 2026-11-24, #522: "you can still
 * open a max of 1 pitch at a time, but the minimum changes from 1 to 0"): `onSelectPitch(null)`.
 * Each call is `pitchCallLabel`'s, so with Hide Scores on an in-play pitch reads "IN PLAY" rather
 * than say runs scored (S75).
 */
export function PitchSequence({
	pitches, selectedPitchNumber, onSelectPitch, scoresHidden = false,
}: { pitches: readonly PitchEvent[];
	/** The open pitch, or `null` with every pitch closed. */
	selectedPitchNumber: number | null;
	/** A pitch opened, or `null` when the open one is closed. */
	onSelectPitch: (pitchNumber: number | null) => void;
	/** Hide Scores for this game (`useScoresHidden`, asked by the room). */
	scoresHidden?: boolean; })
{
	const callOf = (pitch: PitchEvent) => pitchCallLabel(pitch, scoresHidden);
	const newestFirst = [...pitches].reverse();

	function onKeyDown(event: KeyboardEvent<HTMLButtonElement>, index: number)
	{
		const step = event.key === "ArrowDown" ? 1 : event.key === "ArrowUp" ? -1 : 0;
		const next = newestFirst[index + step];
		if (step === 0 || !next) return;
		event.preventDefault();
		onSelectPitch(next.pitchNumber);
		const list = event.currentTarget.closest("[data-pitch-sequence]");
		list?.querySelector<HTMLButtonElement>(`[data-pitch="${next.pitchNumber}"]`)?.focus();
	}

	return (
		<Stack gap={8} data-pitch-sequence aria-label="Pitch sequence" role="list">
			{newestFirst.map((pitch, index) =>
			{
				const open = pitch.pitchNumber === selectedPitchNumber;
				const dimmed = selectedPitchNumber !== null && !open;
				return (
					<Box
						key={pitch.playId || pitch.pitchNumber}
						role="listitem"
						data-testid="pitch-row"
						data-expanded={open}
						data-dimmed={dimmed}
						style={{
							border: "1px solid var(--bt-hairline)",
							borderRadius: 8,
							background: open ? "var(--bt-raised)" : undefined,
							opacity: dimmed ? DIMMED_OPACITY : undefined,
						}}
					>
						<UnstyledButton
							data-pitch={pitch.pitchNumber}
							aria-expanded={open}
							onClick={() => onSelectPitch(open ? null : pitch.pitchNumber)}
							onKeyDown={(event) => onKeyDown(event, index)}
							className="bt-hover"
							w="100%"
							px={14}
							py={10}
							style={{
								// The hover wash keeps inside the row's rounded edge (8px less its 1px border), squared
								// below while the row is open over its detail. Rounding the button, not clipping the row,
								// leaves the focus ring, drawn outside the button, whole.
								borderRadius: open ? "7px 7px 0 0" : 7,
							}}
						>
							<Group justify="space-between" wrap="nowrap">
								<Group gap={10} wrap="nowrap">
									<Box w={12} h={12} style={{
										borderRadius: "50%",
										background: pitchDotColor(pitch),
										flexShrink: 0,
									}}
									/>
									<Box>
										<Text fz={14} fw={700}>
											{pitch.pitchNumber} · {pitch.details.typeDescription ?? pitch.details.type ?? "Pitch"}
										</Text>
										{pitch.pitchData ? <Text fz={12} c="var(--bt-muted)">{speedLabel(pitch.pitchData.startSpeed)}</Text> : null}
									</Box>
								</Group>
								<Group gap={12} wrap="nowrap">
									<Text fz={12} fw={700} tt="uppercase">{callOf(pitch)}</Text>
									{/* The frames' chevron (owner, 2026-11-04: pitch rows were "missing the up and down arrows"). */}
									<Box c="var(--bt-accent)" aria-hidden data-testid="pitch-chevron" data-open={open} style={{
										display: "flex",
									}}
									>
										{open ? <IconChevronUp size={16} /> : <IconChevronDown size={16} />}
									</Box>
								</Group>
							</Group>
						</UnstyledButton>
						{open ? (
							<Stack gap={6} px={14} pb={12} data-testid="pitch-detail">
								{[...pitchDetail(pitch), {
									label: "Result detail",
									value: callOf(pitch),
								}].map((row) => (
									<Group key={row.label} justify="space-between" wrap="nowrap" gap={12}>
										<Text fz={13} c="var(--bt-muted)">{row.label}</Text>
										<Text fz={13} fw={700} ta="right">{row.value}</Text>
									</Group>
								))}
							</Stack>
						) : null}
					</Box>
				);
			})}
		</Stack>
	);
}
