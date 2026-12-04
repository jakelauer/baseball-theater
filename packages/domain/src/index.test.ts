/**
 * The barrel kept for the private Savant package (S228, pre-PR review R1): BT imports domain by subpath, but that
 * package's type checks map `@bt/domain` to this file and its tests load it by path at run time, reading the values
 * pinned here. A floor, not the list of everything it may read: losing the file, or one of these names, breaks it.
 */
import {
	describe, expect, it,
} from "vitest";
import * as barrel from "./index.js";

describe("the domain barrel kept for the private Savant package", () =>
{
	it("re-exports the values that package's tests read", () =>
	{
		expect(barrel.SAVANT_FIELDS.length).toBeGreaterThan(0);
		expect(barrel.PERCENTILE_METRICS.length).toBeGreaterThan(0);
		expect(typeof barrel.PLAYER_FACTS_EXTRACTOR_VERSION).toBe("number");
		expect(typeof barrel.QUALIFIED_PLATE_APPEARANCES_PER_TEAM_GAME).toBe("number");
		expect(typeof barrel.BAT_TRACKING_SWINGS_PER_TEAM_GAME).toBe("number");
		expect(typeof barrel.PERCENTILE_CLOSENESS_TOLERANCE).toBe("number");
	});
});
