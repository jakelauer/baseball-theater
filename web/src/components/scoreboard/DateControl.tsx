import {
	ActionIcon, Drawer, Group, Popover, Skeleton, Text, UnstyledButton,
} from "@mantine/core";
import { useReducedMotion, useWindowEvent } from "@mantine/hooks";
import {
	IconCalendar, IconChevronDown, IconChevronLeft, IconChevronRight,
} from "@tabler/icons-react";
import { useState } from "react";
import type { ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { addDays } from "@bt/domain/calendar-date";
import { useScheduleMonth } from "../../api/scheduleMonth.js";
import { formatDate } from "../../format/datetime.js";
import type { LayoutVariant } from "../../layout/variant.js";
import { useSettings } from "../../settings/store.js";
import { CalendarPanel } from "./CalendarPanel.js";

/** The scoreboard's day path, `/games/<date>`: where the arrows, a pick and `Today` go by default. */
function scoreboardPath(date: string): string
{
	return `/games/${date}`;
}

export interface DateControlProps
{
	/** The day shown, `YYYY-MM-DD`. */
	date: string;
	/** The host's pairing (`useLayoutVariant()` in `AppShellLayout`): a sheet on mobile, a dropdown otherwise. */
	variant: LayoutVariant;
	/** A8's "today" for the calendar's `Today` (`useScoreboardDefaultDate`); `undefined` while it loads. */
	today: string | undefined;
	/** Where a day goes; the scoreboard's `/games/<date>` unless a page (S138) gives its own. */
	dayPath?: (date: string) => string;
	/**
	 * What `Today` on today's month does once the calendar has closed, for a page whose today is not
	 * a day (Standings, S138: its own page with no `date`). Without it, `Today` goes to `today` as a
	 * pick does (the scoreboard).
	 */
	onToday?: () => void;
	/**
	 * The page's own address (path and query), for a page whose address can differ from `dayPath` of
	 * the day shown (Standings, S138: a `?view=`, or a `date` the control can't hold and so reads as
	 * today). A pick then goes unless it would land on this same address. Without it, a pick of the
	 * day shown only closes (the scoreboard, whose address is that day's path).
	 */
	here?: string;
}

/**
 * The scoreboard's date control (S31; S66; S125): ‹ [calendar glyph `SEP 21, 2026` ▾] › on a
 * hairline bar under the header, edge to edge. The arrows sit centered beside the button with a
 * fixed gap at every width, never spread to the bar's ends (B425, #425; owner, 2026-11-23: "should
 * be moved to be next to the calendar with some buffer space to avoid accidentally hitting the
 * calendar"). Previous and next are links to the day before and after (`addDays`), so the day
 * lives in the URL and back / forward work. The middle is A8's `date-selector` button, Raised
 * current while open, which opens `CalendarPanel`: a bottom sheet on mobile sliding up in 200ms
 * (in place, no slide, when the device asks for reduced motion) and a dropdown under the button on
 * medium and desktop. Neither adds to the URL or the history; a click outside or Esc closes it
 * without changing the day.
 *
 * The open state is this component's own, and the scoreboard gives it a `key` of the day, so any
 * change of day (a pick, an arrow, the browser's Back) remounts it closed (A8, "Back"). It asks for
 * the shown day's month (`useScheduleMonth`) as the page loads, so the calendar opens already
 * filled (owner, 2026-11-10: "It should already be loaded.").
 */
export function DateControl({
	date, variant, today, dayPath = scoreboardPath, onToday, here,
}: DateControlProps)
{
	const [open, setOpen] = useState(false);
	const reduceMotion = useReducedMotion();
	const navigate = useNavigate();
	const { favoriteTeamIds } = useSettings();
	useScheduleMonth(date.slice(0, 7));
	// Esc closes the calendar without changing the day wherever focus is (owner, 2026-11-10); the
	// dropdown's own Esc handling only hears it while focus is inside it.
	useWindowEvent("keydown", (event) =>
	{
		if (event.key === "Escape") setOpen(false);
	});

	function goTo(day: string): void
	{
		setOpen(false);
		if (here === undefined ? day !== date : dayPath(day) !== here) void navigate(dayPath(day));
	}

	const panel = (
		<CalendarPanel
			date={date}
			today={today}
			favoriteTeamIds={favoriteTeamIds}
			container={variant === "mobile" ? "sheet" : "dropdown"}
			onPick={goTo}
			isHere={here === undefined ? undefined : (day) => dayPath(day) === here}
			onToday={onToday && (() =>
			{
				setOpen(false);
				onToday();
			})}
			onClose={() => setOpen(false)}
			open={open}
		/>
	);

	const button = (
		<UnstyledButton
			data-testid="date-selector"
			data-open={open || undefined}
			aria-haspopup="dialog"
			aria-expanded={open}
			aria-label={`Choose a date, ${formatDate(date)}`}
			onClick={() => setOpen((was) => !was)}
			px={12}
			py={8}
			style={{
				border: "1px solid var(--bt-hairline)",
				borderRadius: 8,
				background: open ? "var(--bt-raised-current)" : "transparent",
			}}
		>
			<Group gap={8} wrap="nowrap">
				<IconCalendar size={16} aria-hidden />
				<Text size="sm" fw={700} tt="uppercase">{formatDate(date)}</Text>
				<IconChevronDown size={14} aria-hidden />
			</Group>
		</UnstyledButton>
	);

	return (
		<DateBar testId="date-control">
			<ActionIcon component={Link} to={dayPath(addDays(date, -1))} aria-label="Previous day" variant="subtle" color="gray">
				<IconChevronLeft size={20} />
			</ActionIcon>
			{variant === "mobile"
				? (
					<>
						{button}
						<Drawer
							opened={open}
							onClose={() => setOpen(false)}
							position="bottom"
							size="auto"
							withCloseButton={false}
							overlayProps={{
								backgroundOpacity: 0.7,
								color: "var(--bt-dark)",
							}}
							transitionProps={{
								transition: "slide-up",
								duration: reduceMotion ? 0 : 200,
								timingFunction: "ease-out",
							}}
							styles={{
								// The sheet is as tall as the calendar, not the screen (A8 `scoreboard-calendar-open-mobile`).
								content: {
									height: "auto",
									flex: "0 0 auto",
									borderTopLeftRadius: 16,
									borderTopRightRadius: 16,
									background: "var(--bt-raised)",
								},
								body: {
									padding: 0,
								},
							}}
						>
							{panel}
						</Drawer>
					</>
				)
				: (
					<Popover opened={open} onChange={setOpen} position="bottom" width={344} transitionProps={{
						duration: 0,
					}}
					>
						<Popover.Target>{button}</Popover.Target>
						<Popover.Dropdown p={0} bg="var(--bt-raised)" aria-label="Calendar" role="dialog">
							{panel}
						</Popover.Dropdown>
					</Popover>
				)}
			<ActionIcon component={Link} to={dayPath(addDays(date, 1))} aria-label="Next day" variant="subtle" color="gray">
				<IconChevronRight size={20} />
			</ActionIcon>
		</DateBar>
	);
}

/** The date control's hairline bar under the header, edge to edge (it undoes `main`'s padding), which its skeleton shares. */
function DateBar({ testId, children }: { testId: string;
	children: ReactNode; })
{
	return (
		<Group
			component="nav"
			aria-label="Date"
			data-testid={testId}
			justify="center"
			gap="lg"
			wrap="nowrap"
			px="md"
			py={8}
			mx="calc(var(--mantine-spacing-md) * -1)"
			mt="calc(var(--mantine-spacing-md) * -1)"
			style={{
				borderBottom: "1px solid var(--bt-hairline)",
			}}
		>
			{children}
		</Group>
	);
}

/**
 * The date control's place while the page doesn't yet know its day (the undated scoreboard asking the
 * server's default, S111): the same bar, with skeletons for the arrows and the date button, so the bar
 * is there from the start and nothing under it moves when the day arrives (B584, #584; owner,
 * 2026-11-25: "right now the skeleton loading hides even the navigation in places that it doesn't
 * need to, and it's jarring").
 */
export function DateControlSkeleton()
{
	const animate = !useReducedMotion();
	return (
		<DateBar testId="date-control-loading">
			<Skeleton h={28} w={28} radius="sm" animate={animate} />
			{/* The date button: 8px padding around a 20px line, about as wide as `SEP 21, 2026` with its glyphs. */}
			<Skeleton h={38} w={170} radius={8} animate={animate} />
			<Skeleton h={28} w={28} radius="sm" animate={animate} />
		</DateBar>
	);
}
