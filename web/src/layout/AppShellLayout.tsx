import { Box, Drawer } from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import {
	Component, Suspense, lazy, useState,
} from "react";
import { useLocation } from "react-router-dom";
import type { ReactNode } from "react";
import type { AfterUpdate } from "../pwa/afterUpdate.js";
import { UpdatedNotice } from "../pwa/UpdatedNotice.js";
import { CornerSpace, PlayerProvider } from "../components/videos/PlayerProvider.js";
import { AppHeader } from "./AppHeader.js";
import { LiveMarker } from "./LiveMarker.js";
import { NavRail } from "./NavRail.js";
import type { Notice } from "./NoticeSlot.js";
import { NoticeSlot } from "./NoticeSlot.js";
import type { FooterMode, SetFooterMode } from "./footerMode.js";
import { RAIL_WIDTH } from "./nav.js";
import type { LayoutVariant } from "./variant.js";
import { useLayoutVariant } from "./variant.js";

/**
 * The change log modal and the page it holds, loaded the first time the game page's notice (or, while it
 * shows, the menu button there, S285) opens it, so
 * neither is in the entry chunk (S193; S110). A fresh `lazy` each time, since one whose load failed keeps
 * the failure: after a failed load the shell takes a new one, so the next opening tries again.
 */
function loadChangelogModal()
{
	return lazy(() => import("../pwa/ChangelogModal.js").then((m) => ({
		default: m.ChangelogModal,
	})));
}

/**
 * Catches a failed load of the change log modal (a dropped connection right after an update, Claude's
 * review of PR #566): without it `lazy` rethrows during render and, with no boundary above, React
 * unmounts the whole app. It draws nothing and tells the shell, which closes the modal and readies a
 * retry, so the game page stays as it was.
 */
class ChangelogLoadBoundary extends Component<{ onFail: () => void;
	children: ReactNode; }, { failed: boolean }>
{
	override state = {
		failed: false,
	};

	static getDerivedStateFromError(): { failed: boolean }
	{
		return {
			failed: true,
		};
	}

	override componentDidCatch(): void
	{
		this.props.onFail();
	}

	override render(): ReactNode
	{
		return this.state.failed ? null : this.props.children;
	}
}

/**
 * A13's Live strip (S148), alone where the site footer's top edge was (S285; shell-scoreboard A20, owner,
 * 2026-12-01: "Put it at the bottom as if the footer were still there but 0 height"): a band the content
 * column's full width, 10px above and below, black at 40% over the page, `LiveMarker` centred and nothing
 * beside it. It is no `<footer>` and holds nothing else; the shell draws it only while the page's live
 * WebSocket is open.
 */
function LiveStrip()
{
	return (
		<Box
			data-testid="footer-live-strip"
			py={10}
			style={{
				background: "rgb(0 0 0 / 40%)",
			}}
		>
			<LiveMarker />
		</Box>
	);
}

/**
 * The one layout host (ADR-014 rule 8; S60). It is the only reader of the
 * viewport: it settles the pairing once and hands `variant` to the page through
 * `children`, so no page or room asks the viewport itself.
 *
 * - **mobile / medium:** the app header with the burger, which opens the nav
 *   rail as a drawer from the left over the page (S56 A2); following a link closes it.
 * - **desktop:** the 240px rail beside the page; the header has no burger and no wordmark,
 *   since the rail's wordmark is right beside it (owner, 2026-11-12).
 * - **game routes** (`/game/:pk`) draw the game top bar under the app header: on mobile and medium the
 *   app header stays, always shown above the game's own top bar, so its menu button (and through the drawer
 *   More, the menu's foot and the version link) is always one tap away (S285; A20 answer (b), owner,
 *   2026-12-01: "Ratify A20, top bar always"); on desktop the rail stays and the header is left out.
 *
 * The notice slot sits directly under the header (S31 `shell-notice-*`); the reload notice
 * floats fixed at the bottom of the screen instead (shell-scoreboard A6), which `NoticeSlot`
 * decides. The notices' owners pass them in: `notice`, the reload notice (`useUpdateNotice`), and
 * `marker`, the offline marker (S74, `useOfflineNotice`), so both can show at once (A6's
 * Interpretation: the marker stays under the header, only the reload notice floats). On a game
 * route the marker belongs under the game top bar (game-rooms A1), which the game page draws, so
 * the page draws the marker there and the shell leaves it out.
 *
 * After an update (S135, shell-scoreboard A9) `pointer` is the after-update pointer while it shows
 * (`useAfterUpdate`, which already keeps it away whenever A6's box is up). The shell aims it by its
 * own `variant`, never a second viewport read: at the rail's version link on desktop (S285, A20 answer
 * (a)), at the burger on mobile and medium. Opening the drawer while it shows ends it, and the drawer's
 * version link stays highlighted until the drawer closes (A9's `updated-pointer-menu-open-*` frames, A20's
 * `menu-foot-version-highlighted-*`). On a game route at mobile and medium the pointer is not aimed at the
 * header's burger: the shell draws A17's notice in its place (S193, `UpdatedNotice`; A20 keeps A17's
 * notice there, its Interpretation), which a tap turns into the change
 * log over the game page (`ChangelogModal`). Pressing the burger there while the notice shows does the same
 * (`changelogFromPointer`, the one function both call): the notice ends and the change log opens in its modal
 * (owner, 2026-12-01, asked what should happen when a fan opens the menu on a phone or tablet game page while
 * the after-update notice shows, offered "Notice ends, version link highlighted (Recommended)" and "Leave the
 * notice alone": "Notice ends, changelog opens in modal"), and the drawer opens behind it, its version link not
 * highlighted (owner, 2026-12-03, asked whether the drawer should stay closed for that press: "Open both", "The
 * changelog modal and the drawer behind it"). Escape then closes the modal alone, and closing it gives focus to
 * the drawer, which stays open. Both are the same `pointer`, so moving between a game page
 * and another page hands the rest of its 10 seconds over either way (A17, "Moving between pages"), as
 * does turning a tablet to the desktop layout, where the rail's pointer takes over. Whether the modal is
 * open is the shell's state, not the notice's, so it stays open when the notice ends (A6's box coming
 * up, A17's "the modal, once the fan has opened it, stays open").
 *
 * No page ends in a footer (S285; shell-scoreboard A20, owner, 2026-12-01: "Footer redesign. This is how I
 * want it. … move the rest of the footer content to the sidebar as shown here"): the site footer of S142
 * (A14) is gone, its links in the menu (`NavRail`'s More and foot). What stays is A13's Live strip
 * (`LiveStrip`), drawn after `<main>` while the page's live WebSocket is open, as the owner asked: "Put it at
 * the bottom as if the footer were still there but 0 height". Only the page knows whether its socket is open,
 * so it tells the shell through `setFooter`, the setter of a `useState` here that the render prop passes
 * beside `variant` (ADR-024: no store, no context); pages set it with `useFooterMode`, and only `"live"` draws
 * anything now. The strip is never pinned (A14 Short page), but `<main>` grows to fill the window's leftover
 * height, so on a page shorter than the screen the strip sits flush at the window's bottom, and on a taller
 * one it follows the content (B525, #525; A18; A20, the owner at ratification: "it should be all the way at
 * the bottom"). The shell's `.bt-shell` class (`styles.css`) makes it at least the window's height,
 * `100dvh` after a `100vh` fallback, which an inline style can't express.
 *
 * The shell holds the one video player (S198, `PlayerProvider`) around the header, the pages and the
 * Live strip, so a route change never unmounts it and a playing clip carries on in the corner player
 * while the fan browses. While the corner shows, `CornerSpace` after the strip leaves room for it, so
 * the strip scrolls clear above it.
 */
export function AppShellLayout({
	children, notice = null, marker = null, pointer = null,
}: {
	children: (variant: LayoutVariant, setFooter: SetFooterMode) => ReactNode;
	notice?: Notice | null;
	marker?: Notice | null;
	pointer?: AfterUpdate | null;
})
{
	const variant = useLayoutVariant();
	const { pathname } = useLocation();
	const desktop = variant === "desktop";
	const gameRoute = pathname.startsWith("/game/");
	const [opened, { open, close }] = useDisclosure();
	// Bumped each time the burger opens the drawer and keys the drawer's rail, so every opening starts it afresh
	// (More collapsed, A20) even when the drawer reopens before its close transition has unmounted its content.
	const [drawerOpenings, setDrawerOpenings] = useState(0);
	const [drawerHighlight, setDrawerHighlight] = useState(false);
	const [footer, setFooter] = useState<FooterMode>("plain");
	const [changelogOpen, setChangelogOpen] = useState(false);
	// The drawer's `<nav>` while the drawer is mounted: where the change log modal gives focus back when it closes
	// over the open drawer (S285, the menu button opening both), so focus never lands behind the drawer.
	const [drawerNav, setDrawerNav] = useState<HTMLElement | null>(null);
	// Mounted from its first opening on, so its close transition still runs after it closes.
	const [changelogUsed, setChangelogUsed] = useState(false);
	const [ChangelogModal, setChangelogModal] = useState(loadChangelogModal);
	// A failed load: closed, unmounted, and a new `lazy` ready for the next opening.
	const changelogFailed = () =>
	{
		setChangelogOpen(false);
		setChangelogUsed(false);
		setChangelogModal(() => loadChangelogModal());
	};
	const openChangelog = () =>
	{
		setChangelogUsed(true);
		setChangelogOpen(true);
	};
	// The after-update moment taken on a game page: it ends and the change log opens over the game, the one way
	// both A17's notice (`UpdatedNotice`'s tap) and the burger there take it (S193; S285, owner: "Notice ends,
	// changelog opens in modal").
	const changelogFromPointer = () =>
	{
		if (!pointer) return;
		pointer.end();
		openChangelog();
	};
	// However the drawer closes (the burger, a link, the overlay, Escape), its link's highlight goes with it.
	const closeDrawer = () =>
	{
		setDrawerHighlight(false);
		close();
	};
	const onBurger = () =>
	{
		if (opened)
		{
			closeDrawer();
			return;
		}
		// On a game page A17's notice holds the moment: the burger takes it as the notice's tap does, opening the
		// change log in its modal, and opens the drawer behind it as well (owner, 2026-12-03: "Open both"). The
		// version link isn't highlighted there: the modal is already showing what it would point at (the agent's reading).
		if (pointer && gameRoute)
		{
			changelogFromPointer();
		}
		else if (pointer)
		{
			setDrawerHighlight(true);
			pointer.end();
		}
		setDrawerOpenings((n) => n + 1);
		open();
	};

	return (
		<PlayerProvider variant={variant}>
			<Box className="bt-shell">
				{desktop ? (
					<Box
						component="nav"
						aria-label="Main"
						style={{
							width: RAIL_WIDTH,
							flexShrink: 0,
							position: "sticky",
							top: 0,
							height: "100vh",
							// A short window scrolls the rail rather than cutting off its foot (More open adds 144px).
							overflowY: "auto",
							borderRight: "1px solid var(--mantine-color-dark-4)",
						}}
					>
						<NavRail pointer={pointer} />
					</Box>
				) : (
					<Drawer
						opened={opened}
						onClose={closeDrawer}
						// Mantine's Escape listener is the window's, so with the change log's modal open over the drawer
						// one press would close both: the modal takes it alone, the next press closes the drawer.
						closeOnEscape={!changelogOpen}
						size={RAIL_WIDTH}
						padding={0}
						withCloseButton={false}
						title={null}
						aria-label="Navigation"
						styles={{
							body: {
								height: "100%",
							},
						}}
					>
						{/* Focusable by script only (tabIndex -1), for the change log modal to hand focus back to. */}
						<nav ref={setDrawerNav} tabIndex={-1} aria-label="Main" style={{
							height: "100%",
							outline: "none",
						}}>
							<NavRail key={drawerOpenings} onNavigate={closeDrawer} highlight={drawerHighlight} />
						</nav>
					</Drawer>
				)}
				<Box style={{
					flex: 1,
					minWidth: 0,
					display: "flex",
					flexDirection: "column",
				}}>
					{gameRoute && desktop ? null : (
						<AppHeader burger={!desktop} wordmark={!desktop} drawerOpened={opened} onBurger={onBurger} pointer={desktop || gameRoute ? null : pointer} />
					)}
					<NoticeSlot notice={notice} />
					{gameRoute ? null : <NoticeSlot notice={marker} />}
					<Box component="main" px="md" pb="md" pt={gameRoute ? 0 : "md"} style={{
						flexGrow: 1,
					}}>
						{children(variant, setFooter)}
					</Box>
					{footer === "live" ? <LiveStrip /> : null}
					{gameRoute && !desktop ? <UpdatedNotice pointer={pointer} variant={variant} onOpen={() => changelogFromPointer()} /> : null}
					{changelogUsed ? (
						<ChangelogLoadBoundary onFail={changelogFailed}>
							<Suspense fallback={null}>
								<ChangelogModal opened={changelogOpen} onClose={() => setChangelogOpen(false)} variant={variant} returnTo={opened ? drawerNav : null} />
							</Suspense>
						</ChangelogLoadBoundary>
					) : null}
					<CornerSpace variant={variant} />
				</Box>
			</Box>
		</PlayerProvider>
	);
}
