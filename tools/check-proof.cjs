// Maintainer integration check. Run only with a trusted, built QEMU demo.
const {spawnSync} = require("node:child_process");
const {mkdtempSync, readFileSync, writeFileSync} = require("node:fs");
const {join, resolve} = require("node:path");
const assert = require("node:assert/strict");

const cwd = resolve(__dirname, "../media/demo");
const runner = resolve(__dirname, "../plugins/kernel-development-skills/skills/kernel-prove-fix/scripts/prove_fix.py");
const cases = [
  ["before", "after", 3, "SUPPORTED", 0],
  ["before", "before", 1, "NOT FIXED", 1],
  ["after", "after", 1, "NOT REPRODUCED", 1],
  ["before", "skip", 1, "INVALID", 2],
];

function verify(enc, spec, result, folder) {
  const [left, right, runs, verdict, code] = spec;
  assert.equal(result.status, code, result.stderr);
  assert.equal(result.stdout.split("\n")[0], verdict);
  const summary = JSON.parse(readFileSync(join(folder, "summary.json"), "utf8"));
  assert.equal(summary.verdict, verdict);
  assert.equal(summary.runs.length, 2 * runs);
  let raw = 0;
  for (const [i, run] of summary.runs.entries()) {
    const side = i % 2 ? "after" : "before";
    const variant = i % 2 ? right : left;
    assert.equal(run.side, side);
    const name = side + "-" + String(1 + Math.floor(i / 2)).padStart(2, "0");
    const log = readFileSync(join(folder, name + ".log"), "utf8");
    raw += enc.encode(log, [], []).length;
    assert.equal(run.exit_status, 0);
    const markers = log.match(/ratio: (?:FAIL|PASS)/g) || [];
    if (variant === "skip") {
      assert.doesNotMatch(log, /ratio: target/);
      assert.deepEqual(markers, []);
      assert.equal(run.outcome, "invalid");
    } else {
      const failed = variant === "before";
      assert.ok(log.includes("ratio: got " + (failed ? "1/1" : "4/3") + ", expected 4/3"));
      assert.deepEqual(markers, [failed ? "ratio: FAIL" : "ratio: PASS"]);
      assert.equal(run.outcome, failed ? "fault" : "pass");
    }
  }
  const brief = enc.encode(result.stdout, [], []).length;
  assert.ok(brief <= 500 && brief < raw, "brief output exceeded its budget");
  return {verdict, raw, brief};
}

if (require.main === module) {
  const enc = require("tiktoken").get_encoding("o200k_base");
  try {
    for (const spec of cases) {
      const [left, right, runs] = spec;
      const folder = mkdtempSync(join(cwd, ".build", "check-"));
      const result = spawnSync("python3", [runner, "--brief", "--out", folder,
        "--before", "./demo raw-" + left, "--after", "./demo raw-" + right,
        "--runs", String(runs), "--reached", "ratio: target", "--pass-marker",
        "ratio: PASS", "--fault", "ratio: FAIL", "--expect", "ratio: FAIL"],
        {cwd, encoding: "utf8", timeout: 120000 * runs});
      if (result.error) throw result.error;
      writeFileSync(join(folder, "brief.txt"), result.stdout);
      console.log(verify(enc, spec, result, folder));
    }
  } finally {
    enc.free();
  }
}
