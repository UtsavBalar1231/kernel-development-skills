import { readFileSync, writeFileSync, cpSync } from "node:fs";
import { execFileSync } from "node:child_process";

const assets = "../../docs/assets";
cpSync(assets + "/fonts", "public/fonts", { recursive: true });
for (const face of ["space-grotesk", "google-sans-flex"]) {
  const file = face + "-latin-wght-normal.woff2";
  cpSync(
    "node_modules/@fontsource-variable/" + face + "/files/" + file,
    "public/fonts/" + file,
  );
}
cpSync(assets + "/board.svg", "public/board.svg");
const results = {};
for (const name of ["tree", "source", "before", "after", "proof", "invalid"]) {
  const text = readFileSync(
    "../demo/captures/" + name + ".txt",
    "utf8",
  ).trimEnd();
  results[name] = text
    .replace(/^\t\t\t/gm, "")
    .replaceAll("\t", "    ")
    .split("\n");
}
results.proof = results.proof.slice(0, 9);
results.invalid = results.invalid.slice(0, 5);
const root = "../..";
const capture = (...args) =>
  execFileSync("python3", args, { cwd: root, encoding: "utf8" })
    .trim()
    .split("\n");
results.handoff = [
  "$ python3 tools/handoff.py render examples/handoff.json",
  ...capture("tools/handoff.py", "render", "examples/handoff.json"),
];
const skill =
  "plugins/kernel-development-skills/skills/kernel-development-skills/scripts";
const triage = capture(
  skill + "/triage_kernel_change.py",
  "lib/math/rational.c",
);
const start = triage.findIndex((line) => line.includes("lib/math/rational.c"));
if (start === -1) throw Error("Check the triage output before rendering");
results.triage = [
  '$ python3 "$scripts/triage_kernel_change.py" lib/math/rational.c',
  ...triage.slice(start, start + 7),
];
results.control = [
  "$ sed -n 13,19p demo_test.c",
  ...readFileSync("../demo/demo_test.c", "utf8")
    .replace(/^\t/gm, "")
    .replaceAll("\t", "  ")
    .split("\n")
    .slice(12, 19),
];
writeFileSync(
  "src/captures.ts",
  "export const captures = " + JSON.stringify(results, null, 2) + ";\n",
);
