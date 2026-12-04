import {
	Anchor, Box, Collapse, Stack, Text, UnstyledButton,
} from "@mantine/core";
import { useElementSize } from "@mantine/hooks";
import { IconChevronDown, IconChevronUp } from "@tabler/icons-react";
import {
	useId, useLayoutEffect, useRef, useState,
} from "react";
import type { ReactNode, Ref } from "react";
import { Link, useLocation } from "react-router-dom";
import { copyrightYear } from "@bt/domain/copyright-year";
import { DevSessionControl } from "../session/DevSessionControl.js";
import { useSession } from "../session/session.js";
import type { AfterUpdate } from "../pwa/afterUpdate.js";
import { AfterUpdatePointer } from "../pwa/afterUpdate.js";
import {
	CHANGELOG_PATH, NAV, RAIL_WIDTH, activeSection, isChangelog,
} from "./nav.js";
import { VERSION_LINE } from "./version.js";
import { HomeLink } from "./Wordmark.js";

/** The rail's padding (Figma `nav-rail`: 24px). */
const RAIL_PAD = 24;
/** How far past the rail's edge the pointer's box starts (A9 `updated-pointer-desktop`: 11px; Popover adds its arrow's reach, 7px, to the offset). */
const RAIL_POINTER_GAP = 4;

/**
 * The Support & Community link's address, the r/BaseballTheater subreddit (owner, 2026-11-19; A14 Support &
 * Community). Moved here from the site footer with its link when the footer went (S285, A20's More list), so
 * it is still defined once.
 */
const SUPPORT_URL = "https://www.reddit.com/r/BaseballTheater/";

/**
 * The build's version line as the link to the change log (S285; Figma `version-link` 842:18427, shell-scoreboard
 * A20, which takes over A9's `changelog-link` and its job: owner, 2026-12-01: "Turn the version/build text into a
 * link which opens the changelog, and center it in the sidebar"). Its words are `VERSION_LINE`'s, unchanged, 11px
 * Regular in Light with 4px × 8px padding and 6px corners; its accessible name starts with those words and then
 * says where it goes, so voice control finds it by what is on screen. Its states are A9's link's: plain
 * everywhere but the change log itself, where it is current (Primary fill, SemiBold, `aria-current="page"`), and
 * highlighted while the after-update pointer aims at it, or in the drawer opened while the pointer showed (Raised
 * current fill, a 1px Primary Light edge, Primary Light SemiBold words; A20 answer (a), owner: "The version link
 * (Recommended)"). Current wins over highlighted. In the drawer `onNavigate` closes it. It is the pointer's
 * Popover target, so it takes the target's `ref` and `aria-describedby`.
 */
function VersionLink({
	current, highlighted, onNavigate, ref, ...target
}: {
	current: boolean;
	highlighted: boolean;
	onNavigate?: () => void;
	ref?: Ref<HTMLAnchorElement>;
	"aria-describedby"?: string;
})
{
	const lit = highlighted && !current;
	return (
		<Box
			{...target}
			ref={ref}
			component={Link}
			to={CHANGELOG_PATH}
			onClick={onNavigate}
			aria-label={`${VERSION_LINE}, changelog`}
			aria-current={current ? "page" : undefined}
			data-testid="version-line"
			data-current={current || undefined}
			data-highlighted={lit || undefined}
			className={current ? undefined : "bt-hover"}
			style={{
				display: "inline-block",
				padding: lit ? "3px 7px" : "4px 8px",
				borderRadius: 6,
				background: current ? "var(--bt-primary)" : lit ? "var(--bt-raised-current)" : "transparent",
				border: lit ? "1px solid var(--bt-primary-light)" : undefined,
			}}
		>
			<Text component="span" fz={11} fw={current || lit ? 600 : 400} c={lit ? "var(--bt-primary-light)" : "var(--bt-light)"}>
				{VERSION_LINE}
			</Text>
		</Box>
	);
}

/** One link of the foot's legal line: 11px Regular in Light, same tab, a Mantine `Anchor` for the site-wide hover; in the drawer `onNavigate` closes it. */
function FootLink({
	to, onNavigate, children,
}: { to: string;
	onNavigate?: () => void;
	children: ReactNode; })
{
	return (
		<Anchor component={Link} to={to} onClick={onNavigate} fz={11} c="var(--bt-light)" lh="16px">
			{children}
		</Anchor>
	);
}

/** A pipe between two of the foot's links, 6px either side, muted and decorative, so a screen reader hears three links, not "vertical bar" (A20 menu's foot). */
function Pipe()
{
	return (
		<Text component="span" aria-hidden="true" fz={11} c="var(--bt-muted)" mx={6}>
			|
		</Text>
	);
}

/**
 * The menu's foot (S285; Figma `menu-foot` 842:18458, A20), what is left of the site footer (owner, 2026-12-01:
 * "move the rest of the footer content to the sidebar as shown here"): three lines 4px apart, centred in the
 * menu's column at its very bottom: `version` (the version link), `© {year} Baseball Theater` (11px, muted; the
 * year from `copyrightYear`, the one year function, as the footer's line had it) and Attributions | Privacy |
 * Terms of Use, each a link in the same tab, labelled as the owner's screenshot shows them. Nothing in it is a
 * heading, and Your Data is not on its line (More holds it). In the drawer `onNavigate` closes it when a
 * link is chosen, as every other link in it does.
 */
function MenuFoot({ version, onNavigate }: { version: ReactNode;
	onNavigate?: () => void; })
{
	return (
		<Stack gap={4} align="center" data-testid="menu-foot">
			{version}
			<Text fz={11} c="var(--bt-muted)" lh="16px" ta="center">
				© {copyrightYear(new Date())} Baseball Theater
			</Text>
			<Text component="div" fz={11} lh="16px" ta="center" data-testid="menu-foot-legal">
				<FootLink to="/attributions" onNavigate={onNavigate}>Attributions</FootLink>
				<Pipe />
				<FootLink to="/privacy" onNavigate={onNavigate}>Privacy</FootLink>
				<Pipe />
				<FootLink to="/terms" onNavigate={onNavigate}>Terms of Use</FootLink>
			</Text>
		</Stack>
	);
}

/** One link of More's list: 36px tall, 14px Regular in Light, indented 12px past More's label (A20 More). */
const MORE_LINK_STYLE = {
	display: "flex",
	alignItems: "center",
	height: 36,
	paddingLeft: 44,
	borderRadius: 8,
} as const;

/**
 * The menu's **More** list (S285; Figma `menu-more` 842:18499, A20; owner, 2026-12-01: "Add an expandable menu to
 * the left sidebar with a separator above it, called "More", which toggles a sub-list of links. The links which go
 * there are About, Support & Community, Changelog, and Your Data"): a hairline across the menu's column, 8px under
 * it a `<button>` drawn as a nav item, its label at the nav labels' inset and a decorative chevron at its right,
 * `aria-expanded` and `aria-controls` naming its list. The list is Mantine's `Collapse`, which hides it from
 * screen readers and the tab order while closed: About, Support & Community (it leaves BT, so a new tab with
 * `rel="noopener noreferrer"` and no external-link icon, as the footer's link had it), Changelog and, for a
 * signed-in fan only, Your Data (`/settings` is signed-in only, ADR-027; A20 Interpretation). Choosing a link in the
 * drawer closes it (`onNavigate`).
 *
 * It always starts collapsed (owner: "Always starts collapsed"): its state is this component's `useState` alone,
 * never the settings store, storage or the URL. A load starts it closed; a new page closes it, a new page being a
 * new pathname (the agent's reading of A20's "on every page", so a game's room tab and a scoreboard day count too),
 * reset during render when the path differs from the one it was last drawn for, so going back to a page never
 * reopens it; and the drawer's host keys its rail by each opening (`AppShellLayout`), so every opening starts it
 * closed. It stays mounted across pages, so a link chosen from its list keeps a focus target: in the rail, when
 * the list held focus as the page changed, focus moves to the More button. That is checked in a layout effect
 * after the commit, which works because `Collapse` keeps the closing list's DOM (and so the focused link) through
 * its transition; a zero duration would unmount the links first. In the drawer (`onNavigate`) it moves nothing,
 * since the drawer closes and Mantine hands focus back to the menu button.
 */
function MoreList({ signedIn, onNavigate }: { signedIn: boolean;
	onNavigate?: () => void; })
{
	const { pathname } = useLocation();
	const [open, setOpen] = useState(false);
	const [drawnFor, setDrawnFor] = useState(pathname);
	if (drawnFor !== pathname)
	{
		setDrawnFor(pathname);
		setOpen(false);
	}
	const buttonRef = useRef<HTMLButtonElement>(null);
	const listRef = useRef<HTMLDivElement>(null);
	// Skips the first run: only a change of page moves focus.
	const seenPath = useRef(pathname);
	useLayoutEffect(() =>
	{
		if (seenPath.current === pathname) return;
		seenPath.current = pathname;
		if (onNavigate) return;
		if (listRef.current?.contains(document.activeElement)) buttonRef.current?.focus();
	}, [pathname, onNavigate]);
	const listId = useId();
	const Chevron = open ? IconChevronUp : IconChevronDown;
	return (
		<Box pt={8} style={{
			borderTop: "1px solid var(--bt-hairline)",
		}}>
			<UnstyledButton
				ref={buttonRef}
				aria-expanded={open}
				aria-controls={listId}
				onClick={() => setOpen((was) => !was)}
				className="bt-hover"
				w="100%"
				style={{
					display: "flex",
					alignItems: "center",
					gap: 12,
					height: 44,
					padding: "12px 16px",
					borderRadius: 8,
				}}
			>
				{/* The nav marker's width, so More's label sits at the nav labels' inset. */}
				<Box aria-hidden style={{
					width: 4,
					flexShrink: 0,
				}} />
				<Text component="span" fz={15} c="var(--bt-light)" style={{
					flex: 1,
				}}>
					More
				</Text>
				<Chevron size={16} aria-hidden="true" color="var(--bt-light)" />
			</UnstyledButton>
			<Collapse in={open} id={listId} ref={listRef}>
				<Box component="ul" m={0} p={0} style={{
					listStyle: "none",
				}}>
					<li>
						<Box component={Link} to="/about" onClick={onNavigate} className="bt-hover" style={MORE_LINK_STYLE}>
							<Text component="span" fz={14} c="var(--bt-light)">About</Text>
						</Box>
					</li>
					<li>
						<Box component="a" href={SUPPORT_URL} target="_blank" rel="noopener noreferrer" onClick={onNavigate} className="bt-hover" style={MORE_LINK_STYLE}>
							<Text component="span" fz={14} c="var(--bt-light)">Support & Community</Text>
						</Box>
					</li>
					<li>
						<Box component={Link} to={CHANGELOG_PATH} onClick={onNavigate} className="bt-hover" style={MORE_LINK_STYLE}>
							<Text component="span" fz={14} c="var(--bt-light)">Changelog</Text>
						</Box>
					</li>
					{signedIn ? (
						<li>
							<Box component={Link} to="/settings" onClick={onNavigate} className="bt-hover" style={MORE_LINK_STYLE}>
								<Text component="span" fz={14} c="var(--bt-light)">Your Data</Text>
							</Box>
						</li>
					) : null}
				</Box>
			</Collapse>
		</Box>
	);
}

/**
 * The 240px nav rail (S31 `nav-rail`): wordmark (the link home), sections with the active one
 * filled Primary and marked `aria-current`, then, under a hairline, the **More** list (S285), and at
 * its very bottom the menu's foot (S285): the version link, the copyright line and the legal links. The
 * desktop host shows it beside the page; on mobile and medium it is the drawer's content, and
 * `onNavigate` closes the drawer.
 *
 * S285 (shell-scoreboard A20, ratified 2026-12-01) moved the site footer's content here and removed the
 * menu's own Changelog item (owner, 2026-12-01: "Remove the Changelog button from the sidebar"; "Footer
 * redesign. This is how I want it. … move the rest of the footer content to the sidebar as shown here"):
 * the change log is reached from the version link and from More, which always starts collapsed (owner:
 * "Always starts collapsed"; each new page closes it, `MoreList`).
 *
 * After an update (S135) the rail's host passes `pointer`, and the after-update pointer aims at the
 * version link, highlighted while it shows (A20 answer (a)); the drawer's host passes `highlight` instead,
 * when the drawer was opened while the pointer showed (A9's `updated-pointer-menu-open-*` frames, A20's
 * `menu-foot-version-highlighted-*`).
 *
 * Values from the Figma `nav-rail` (Active=Scoreboard, 163:919; S83): 24px
 * padding, 32px from the wordmark to the list, items 8px apart, each 44px tall
 * with an 8px radius and 12px / 16px padding; a 4×20 marker (2px radius) 12px
 * before the label, Primary Light on the active item and transparent on the
 * others, so every label sits at the same inset; labels 15px Light, the active
 * one SemiBold; the active item filled Primary (`color/brand/primary`, #CE0F0F);
 * the foot's lines 11px. An item that isn't active takes the Light wash on hover
 * (`.bt-hover`); the active one is already filled.
 */
export function NavRail({
	onNavigate, pointer = null, highlight = false,
}: {
	onNavigate?: () => void;
	pointer?: AfterUpdate | null;
	highlight?: boolean;
})
{
	const { pathname } = useLocation();
	// The link's width (its words in the loaded font, border box), so the pointer's gap clears the rail's edge.
	const { ref: linkRef, width: linkWidth } = useElementSize<HTMLAnchorElement>();
	const signedIn = useSession().status === "signedIn";
	const active = activeSection(pathname);

	return (
		<Stack mih="100%" justify="space-between" p={RAIL_PAD} gap="md">
			<Stack gap={32}>
				<Box>
					<HomeLink onClick={onNavigate} />
				</Box>
				<Stack gap={8}>
					<Stack gap={8} component="ul" m={0} p={0} style={{
						listStyle: "none",
					}}>
						{NAV.filter((item) => signedIn || !item.signedInOnly).map((item) =>
						{
							const isActive = item.to === active;
							return (
								<li key={item.to}>
									<Box
										component={Link}
										to={item.to}
										onClick={onNavigate}
										aria-current={isActive ? "page" : undefined}
										data-active={isActive || undefined}
										className={isActive ? undefined : "bt-hover"}
										style={{
											display: "flex",
											alignItems: "center",
											gap: 12,
											height: 44,
											padding: "12px 16px",
											borderRadius: 8,
											background: isActive ? "var(--bt-primary)" : "transparent",
										}}
									>
										<Box
											data-testid="nav-marker"
											aria-hidden
											style={{
												width: 4,
												height: 20,
												borderRadius: 2,
												flexShrink: 0,
												background: isActive ? "var(--bt-primary-light)" : "transparent",
											}}
										/>
										<Text component="span" fz={15} fw={isActive ? 600 : 400} c="var(--bt-light)">
											{item.label}
										</Text>
									</Box>
								</li>
							);
						})}
					</Stack>
					<MoreList signedIn={signedIn} onNavigate={onNavigate} />
				</Stack>
			</Stack>
			<Stack gap="xs">
				<DevSessionControl />
				<MenuFoot
					onNavigate={onNavigate}
					version={(
						// Aimed at the centred link, the popover sits 11px past the rail's edge (A9 `updated-pointer-desktop`),
						// its foot level with the link: the gap is what the rail leaves right of the link, plus that.
						<AfterUpdatePointer pointer={pointer} position="right-end" offset={(RAIL_WIDTH - linkWidth) / 2 + RAIL_POINTER_GAP}>
							<VersionLink ref={linkRef} current={isChangelog(pathname)} highlighted={highlight || pointer !== null} onNavigate={onNavigate} />
						</AfterUpdatePointer>
					)}
				/>
			</Stack>
		</Stack>
	);
}
