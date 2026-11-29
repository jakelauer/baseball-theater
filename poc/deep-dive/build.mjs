// Builds index.html from page.src.html and data/scene.json (run: node poc/deep-dive/build.mjs).
// The scene holds numbers only; no video, frame or still goes into the page.
import { readFileSync, writeFileSync } from "node:fs";
const dir = new URL(".", import.meta.url);
const src = readFileSync(new URL("page.src.html", dir), "utf8");
const data = JSON.stringify(JSON.parse(readFileSync(new URL("data/scene.json", dir), "utf8"))).replaceAll("</", "<\\/");
if (!src.includes("/*__BT_DATA__*/")) throw new Error("data marker missing");
writeFileSync(new URL("index.html", dir), src.replace("/*__BT_DATA__*/", () => data));
console.log("index.html", Math.round((src.length + data.length) / 1024), "KB");
