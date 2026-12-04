import { defineConfig } from "vitest/config";

// The spec selector's unit tests (S152), e2e's `test` task in `pnpm verify` (ADR-030). Only
// that one file: every `*.spec.ts` here starts a browser, which `pnpm verify` never does (law P8).
export default defineConfig({
	test: {
		coverage: {
			// Floors (law L6; S168 made this a unit): the measured value rounded down, ratchet only.
			// Measured 2026-12-04 (S309): lines 27.04, branches 96.2, functions 93.75, statements 27.04.
			thresholds: {
				lines: 27,
				branches: 96,
				functions: 93,
				statements: 27,
			},
		},
		root: import.meta.dirname,
		include: ["select-specs.test.ts"],
	},
});
