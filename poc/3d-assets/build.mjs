// Builds index.html from page.src.html and the committed generic assets (run: node poc/3d-assets/build.mjs).
// Everything embedded is generated or public domain and carries no mark: the rigged body, the uniform maps,
// two cleaned USGS aerial field textures, and OpenStreetMap outlines (ODbL) for the same two parks.
import { readFileSync, writeFileSync } from "node:fs";
const dir = new URL(".", import.meta.url);
const read = (p) => readFileSync(new URL(p, dir));
const b64 = (p, mime) => `data:${mime};base64,${read(p).toString("base64")}`;
const json = (p) => JSON.parse(read(p).toString("utf8"));
const osm = json("../3d-replay/source/osm-parks.json");
const park = (key, id, name) => ({ name, ...json(`data/${key}-field.json`), aerial: b64(`assets/${key}-field-aerial.webp`, "image/webp"),
	boundary: osm[id].boundary, grass: osm[id].grass ?? null, infieldDirt: osm[id].infieldDirt, infieldGrass: osm[id].infieldGrass ?? null });
const data = {
	athlete: json("data/athlete.json"), unwrap: json("data/unwrap-test.json"),
	glb: read("assets/generic-athlete.glb").toString("base64"),
	regions: b64("assets/uniform-regions.png", "image/png"), backmap: b64("assets/uniform-backmap.png", "image/png"), unwrapDemo: b64("assets/unwrap-demo.png", "image/png"),
	parks: { coors: park("coors", "19", "Coors Field"), nats: park("nats", "3309", "Nationals Park") },
};
const src = read("page.src.html").toString("utf8");
if (!src.includes("/*__BT_DATA__*/")) throw new Error("data marker missing");
const out = src.replace("/*__BT_DATA__*/", () => JSON.stringify(data).replaceAll("</", "<\\/"));
writeFileSync(new URL("index.html", dir), out);
console.log("index.html", Math.round(out.length / 1024), "KB");
