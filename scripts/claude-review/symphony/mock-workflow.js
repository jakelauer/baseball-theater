/* global URL, console */
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const { args, result } = JSON.parse(readFileSync(0, "utf8"));
const script = readFileSync(new URL("../../../.claude/workflows/bt-review-lane.js", import.meta.url), "utf8");
let calls = 0;
const output = await runInNewContext(`(async () => {${script.replace(/^export /, "")}\n})()`, {
	args,
	agent: async (prompt, options) => {
		calls++;
		if (options.label !== args.slot || options.model !== args.model || options.effort !== args.effort
			|| !options.schema.required.includes("complete") || !prompt.includes(args.plan)) {
			throw new Error("Workflow lost its lane routing or output contract");
		}
		return result;
	},
}, { timeout: 5000 });
if (calls !== 1) {
	throw new Error("Expected exactly one reviewer launch");
}
console.log(JSON.stringify(output));
