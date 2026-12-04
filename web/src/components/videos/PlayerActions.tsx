import {
	Button, Group, Menu,
} from "@mantine/core";
import {
	IconCheck, IconCopy, IconExternalLink, IconPictureInPicture, IconSettings, IconShare, IconX,
} from "@tabler/icons-react";
import type { VideoQuality } from "@bt/domain/video-quality";
import type { ReactNode } from "react";
import { useEffect, useState } from "react";

/** How long "Copied" (or "Couldn't copy") stays on the copy button, in ms. */
const COPIED_MS = 2000;

/** One small palette button: a quiet text button with its icon, the same in every slot. */
function ActionButton({
	icon, children, ...rest
}: { icon: ReactNode;
	children: ReactNode;
	onClick?: () => void;
	component?: "a";
	href?: string;
	target?: string;
	rel?: string; })
{
	return (
		<Button variant="subtle" color="gray" size="compact-sm" c="var(--bt-light)" leftSection={icon} {...rest}>
			{children}
		</Button>
	);
}

/**
 * The quality picker (owner, 2026-11-12: "video player needs a quality selector for the
 * several qualities the api shows"): a menu of `videoQualities`' entries with the playing one
 * checked. With one quality there is nothing to pick, so it draws nothing.
 */
export function QualityPicker({
	qualities, current, onChange,
}: { qualities: readonly VideoQuality[];
	current: VideoQuality;
	onChange: (quality: VideoQuality) => void; })
{
	if (qualities.length < 2) return null;
	return (
		<Menu position="top-end" withinPortal={false}>
			<Menu.Target>
				<Button variant="subtle" color="gray" size="compact-sm" c="var(--bt-light)" leftSection={<IconSettings size={14} />} aria-label={`Quality: ${current.label}`}>
					{current.label}
				</Button>
			</Menu.Target>
			<Menu.Dropdown aria-label="Quality">
				{qualities.map((quality) => (
					<Menu.Item
						key={quality.id}
						onClick={() => onChange(quality)}
						aria-current={quality.id === current.id ? "true" : undefined}
						leftSection={quality.id === current.id ? <IconCheck size={14} /> : <span style={{
							display: "inline-block",
							width: 14,
						}}
						/>}
					>
						{quality.label}
					</Menu.Item>
				))}
			</Menu.Dropdown>
		</Menu>
	);
}

/**
 * The player's palette of clickables (owner, 2026-11-12: "video player needs a palette of
 * helpful clickables (copy link, direct link, download, share)"). BT has no page of its own for a single clip (public playback catalogs
 * are out of scope), so Copy link, Direct and Share work on the clip's own video file: `fileUrl`
 * (`fileQuality`: the MP4 playing, or the same cut's MP4 while an HLS stream plays, since a
 * playlist is not something to open or send). Only when MLB gave no MP4 of that cut do
 * Copy link, Direct and Share fall back to the stream. MLB.com is the one action that opens a page
 * rather than the file: MLB's own page for the clip.
 *
 * There is no Download (S251): S151's button saved MLB's file to the device, a whole condensed game
 * included, which a legal research note the owner read ranked the highest risk BT carries, and the
 * owner chose to drop it (2026-11-28: "Let's ditch the download option. We already have the direct
 * link"). Direct still opens MLB's own file, where the browser's own save works.
 *
 * S253 credits MLB by linking the clip's page there, in the owner's words (2026-11-28):
 * "Change Direct Link to just Direct, then add another link labeled MLB.com". The player's disclaimer
 * stays as it is, and the corner player, which draws no actions row, shows neither.
 *
 * - **Copy link** puts that URL on the clipboard and reads "Copied" for two seconds, or
 *   "Couldn't copy" when the browser has no clipboard or refuses the write.
 * - **Direct** (S253 shortened its label) opens the file in a new tab.
 * - **MLB.com** (S253) opens the clip's page on MLB.com (`mlbPageUrl`, built only by the domain's
 *   `mlbVideoPageUrl`) in a new tab. It is drawn only when the clip has one, and only an `https://`
 *   one (a guard behind the domain's own check): a Search result, a game stored before S253 or a
 *   recording with no slug has no page to link, and Direct stays.
 * - **Share** opens the device's share sheet with the title and URL. It is drawn only where the
 *   browser has one (`navigator.share`) that takes this title and URL (`navigator.canShare`, where
 *   the browser has it); elsewhere Copy link already does what a fallback would (owner, 2026-11-23,
 *   #417: "I would prefer that we just don't show the share option if it isn't available").
 * - **Mini player** (S198, YouTube's miniplayer button), when the player passes `onMiniPlayer`: sends
 *   the clip to the corner player, playing on, and leaves the fan on the page beneath.
 */
export function PlayerActions({
	title, url, fileUrl, mlbPageUrl = null, onMiniPlayer,
}: { title: string;
	/** The URL being played. */
	url: string;
	/** The clip's MP4 (`fileQuality`), or null when MLB gave only a stream of this cut. */
	fileUrl: string | null;
	/** The clip's page on MLB.com (S253, `MediaHighlight.mlbPageUrl`); null or absent draws no MLB.com action. */
	mlbPageUrl?: string | null;
	/** Sends the clip to the corner player (S198); without it there is no Mini player button. */
	onMiniPlayer?: () => void; })
{
	const link = fileUrl ?? url;
	// Only an https:// page is linked (S253): `mlbVideoPageUrl` builds no other, so anything else is a bad record.
	const mlbPage = mlbPageUrl?.startsWith("https://") ? mlbPageUrl : null;
	const [copy, setCopy] = useState<"idle" | "copied" | "failed">("idle");
	useEffect(() =>
	{
		if (copy === "idle") return;
		const timer = window.setTimeout(() => setCopy("idle"), COPIED_MS);
		return () => window.clearTimeout(timer);
	}, [copy]);

	const copyLink = () =>
	{
		// `navigator.clipboard` is missing outside a secure context and in some web views.
		if (!navigator.clipboard)
		{
			setCopy("failed");
			return;
		}
		navigator.clipboard.writeText(link).then(() => setCopy("copied"), () => setCopy("failed"));
	};
	const payload = {
		title,
		url: link,
	};
	// `canShare` is newer than `share` (older Safari has only `share`), so its absence doesn't hide Share.
	const canShare = typeof navigator.share === "function" && (typeof navigator.canShare !== "function" || navigator.canShare(payload));
	const share = () =>
	{
		navigator.share(payload).catch(() =>
		{
			// The reader closed the share sheet: nothing to do.
		});
	};

	const copyIcon = copy === "copied" ? <IconCheck size={14} /> : copy === "failed" ? <IconX size={14} /> : <IconCopy size={14} />;
	return (
		<Group gap={4} wrap="wrap" role="toolbar" aria-label="Video actions" data-testid="player-actions">
			<ActionButton icon={copyIcon} onClick={copyLink}>
				{copy === "copied" ? "Copied" : copy === "failed" ? "Couldn't copy" : "Copy link"}
			</ActionButton>
			<ActionButton icon={<IconExternalLink size={14} />} component="a" href={link} target="_blank" rel="noopener noreferrer">
				Direct
			</ActionButton>
			{mlbPage ? (
				<ActionButton icon={<IconExternalLink size={14} />} component="a" href={mlbPage} target="_blank" rel="noopener noreferrer">
					MLB.com
				</ActionButton>
			) : null}
			{canShare ? (
				<ActionButton icon={<IconShare size={14} />} onClick={share}>
					Share
				</ActionButton>
			) : null}
			{onMiniPlayer ? (
				<ActionButton icon={<IconPictureInPicture size={14} />} onClick={onMiniPlayer}>
					Mini player
				</ActionButton>
			) : null}
		</Group>
	);
}
