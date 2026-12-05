import {
	describe, expect, it,
} from "vitest";
import { admit } from "./admission.ts";
import type { Gate } from "./admission.ts";
import { makeClaim } from "./claims.ts";
import type { Claim, RunJournal } from "./claims.ts";
import type { BacklogItem } from "./search.ts";

const at = "2026-12-04T05:00:00.000Z";
const story = (id: string, fields: Partial<BacklogItem> = {}): BacklogItem => ({
	id,
	kind: "story",
	status: "todo",
	priority: 1000,
	title: id,
	dependsOn: [],
	preferAfter: [],
	design: [],
	source: null,
	body: "",
	scopeFiles: ["web/src/routes.tsx"],
	note: "",
	...fields,
});

function snapshot(items: BacklogItem[], events: RunJournal["events"] = [], claims: Claim[] = [], gate: Gate = "open", n = 10)
{
	return admit({
		id: "R20261204T050000Z",
		n,
		c: 2,
		startedAt: at,
		events,
	}, items, claims, gate, (files) => ({
		files,
		flags: files.map((f) => f.startsWith("scripts/")),
	}), () => undefined);
}

describe("run admission", () =>
{
	it("chooses the next eligible item after design and dependency constraints", () =>
	{
		const result = snapshot([
			story("S1", {
				design: ["S3"],
			}),
			story("S2", {
				dependsOn: ["S3"],
			}),
			story("S3", {
				priority: 3000,
			}),
		]);
		expect(result.candidate?.id).toBe("S3");
		expect(result.skipped?.map(({ id }) => id)).toEqual(["S1", "S2"]);
	});

	it("reports true stacks and hot-file merge order without relaxing a barrier", () =>
	{
		const events: RunJournal["events"] = [{
			kind: "item-start",
			id: "S1",
			at,
		}];
		const claimed = makeClaim("S1", {
			files: ["web/src/routes.tsx"],
		}, [false]);
		const related = story("S2", {
			dependsOn: ["S1"],
		});
		expect(snapshot([related], events, [claimed]).candidate).toMatchObject({
			id: "S2",
			stackOn: "S1",
			mergeAfter: ["S1"],
		});
		const tooling = story("S2", {
			scopeFiles: ["scripts/runner.sh"],
		});
		expect(snapshot([tooling, story("S3")], events, [claimed]).state).toBe("waiting-for-barrier");
	});

	it("holds when journal and claims disagree, no slots remain, or the review gate is closed", () =>
	{
		const items = [story("S2")];
		const events: RunJournal["events"] = [{
			kind: "item-start",
			id: "S1",
			at,
		}];
		expect(snapshot(items, events).state).toBe("reconcile-claims");
		expect(snapshot(items, events, [], "open", 1).state).toBe("at-capacity");
		expect(snapshot(items, [], [], "closed").state).toBe("closed");
		expect(snapshot(items, [{
			kind: "interrupted",
			at,
		}]).state).toBe("closed");
	});

	it("keeps grouped bugs together under a story-only debt hold", () =>
	{
		const bugs = [
			story("B20", {
				kind: "bug",
				group: "same",
				priority: 2000,
			}),
			story("B10", {
				kind: "bug",
				group: "same",
				priority: 3000,
			}),
		];
		expect(snapshot([story("S1"), ...bugs], [], [], "bugs-only").candidate).toMatchObject({
			id: "B10",
			members: ["B10", "B20"],
		});
	});

	it("does not split a group with a blocked member", () =>
	{
		const items = [
			story("B10", {
				kind: "bug",
				group: "same",
				status: "blocked",
			}),
			story("B20", {
				kind: "bug",
				group: "same",
			}),
		];
		expect(snapshot(items).state).toBe("no-candidate");
	});
});
