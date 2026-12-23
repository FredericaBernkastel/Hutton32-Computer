// Compiles src/ with the Spade compiler of package.json: `npm ci --ignore-scripts`, then
// `node compile.mjs [OUT.sv]`. Prints the compiler's report; exits 1 when it has an error.
import { mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { runSpade } from "@spade-lang/spade";

const here = dirname(fileURLToPath(import.meta.url));
const out = process.argv[2] ?? join(here, "build", "component_basis.sv");
const root = "component_basis"; // the project's name in swim.toml

const files = Object.fromEntries(readdirSync(join(here, "src")).filter((f) => f.endsWith(".spade"))
  .map((f) => [f, readFileSync(join(here, "src", f), "utf8")]));
// a source is given as ROOT,NAMESPACE,FILE: main.spade is the root, X.spade its module X
const args = Object.keys(files).map((f) => `${root},${f === "main.spade" ? root : `${root}::${f.slice(0, -6)}`},${f}`);

const report = [];
const write = (bytes) => { if (bytes) report.push(new TextDecoder().decode(bytes)); };
let made, failed = false;
try {
  made = await runSpade(["--no-color", "-o", "out.sv", "--item-list", "items.json", ...args], files, { stdout: write, stderr: write });
} catch (e) {
  failed = true;
  made = e.files;
  if (e.constructor.name !== "Exit") report.push(String(e.stack));
}
if (report.length) console.log(report.join("").trimEnd());
if (!failed && made?.["out.sv"]) {
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, made["out.sv"]);
  if (made["items.json"]) writeFileSync(join(dirname(out), "items.json"), made["items.json"]);
  console.log(`${args.length} files compiled to ${out}`);
} else {
  process.exitCode = 1;
}
