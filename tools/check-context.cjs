// Maintainer-only regression check. Install tiktoken@1.0.22 under tools/.
const {readFileSync, readdirSync} = require("node:fs");
const {join} = require("node:path");
const enc = require("tiktoken").get_encoding("o200k_base");
const root = join(__dirname, "../plugins/kernel-development-skills/skills");
const budgets = {
  "kernel-development-skills": 1500,
  "kernel-patch-review": 1200,
  "kernel-prove-fix": 1100,
};
function check(label, count, max) {
  console.log(label, count, "/", max);
  if (!(count <= max)) process.exitCode = 1;
}
const skills = readdirSync(root, {withFileTypes:true}).filter(d => d.isDirectory());
if (skills.length !== Object.keys(budgets).length) throw Error("Update the skill budgets");
let startup = 0;
for (const {name} of skills) {
  const file = readFileSync(join(root, name, "SKILL.md"), "utf8");
  const meta = file.split("---\n")[1];
  const fields = meta.match(/^(name|description): .+$/gm);
  if (fields?.length !== 2 || !fields.includes("name: " + name) ||
      !fields.some(f => /^description: [^|>]/.test(f))) {
    throw Error("Expected a name and one-line description for " + name);
  }
  startup += enc.encode(fields.join("\n")).length;
  check(name, enc.encode(file).length, budgets[name]);
  const dir = join(root, name, "references");
  let largest = 0;
  for (const ref of readdirSync(dir).filter(f => f.endsWith(".md"))) {
    const sections = readFileSync(join(dir, ref), "utf8").split(/(?=^## )/m);
    for (const section of sections) {
      const size = enc.encode(section).length;
      largest = Math.max(largest, size);
      if (size > 1500) console.error(ref, section.split("\n")[0], size);
    }
  }
  check(name + " largest reference section", largest, 1500);
}
check("Discovery (all names and descriptions)", startup, 300);
enc.free();
