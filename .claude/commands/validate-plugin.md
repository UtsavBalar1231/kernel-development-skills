---
description: Runs this repository's full validation suite for the kernel-development-skills plugin (Claude and Codex validators, script compile and help checks, version consistency, description limits, and genericity and style greps). Use before calling any packaging, manifest, SKILL.md, reference, or script change done.
---

Run each block from the repository root and report every command with its exit code. Report failures; do not paper over them.

```bash
P=plugins/kernel-development-skills
claude plugin validate --strict $P; echo "exit=$?"
claude plugin validate --strict .; echo "exit=$?"
V=~/.codex/skills/.system
[ -f $V/skill-creator/scripts/quick_validate.py ] && for s in $P/skills/*/; do python3 $V/skill-creator/scripts/quick_validate.py $s; echo "exit=$?"; done
[ -f $V/plugin-creator/scripts/validate_plugin.py ] && { python3 $V/plugin-creator/scripts/validate_plugin.py $P; echo "exit=$?"; }
python3 -m py_compile $P/skills/*/scripts/*.py; echo "py_compile exit=$?"
for s in $P/skills/*/scripts/*.py; do python3 $s --help >/dev/null; echo "$(basename $s) --help exit=$?"; done
python3 -m unittest discover -s tests; echo "unittest exit=$?"; find tests $P/skills -name __pycache__ -exec rm -rf {} +
command -v uv >/dev/null && { uv run --quiet --python 3.9 python -m unittest discover -s tests; echo "unittest py3.9 exit=$?"; find tests $P/skills -name __pycache__ -exec rm -rf {} +; }
just context; echo "context budget exit=$?"
command -v ruff >/dev/null && { ruff check --no-cache .; echo "ruff exit=$?"; }
for f in $(git ls-files -co --exclude-standard '*.json'); do jq empty "$f" || echo "INVALID JSON: $f"; done
gh skill publish --dry-run; echo "gh skill exit=$?"
```

Version consistency and description limits:

```bash
python3 - <<'EOF'
import glob, json, re
P = "plugins/kernel-development-skills"
j = lambda p: json.load(open(p))
cm = j(".cursor-plugin/marketplace.json")
skill = open(f"{P}/skills/kernel-development-skills/SKILL.md").read()
fm = skill.split("---")[1]
v = {
    "plugin.json": j(f"{P}/plugin.json")["version"],
    ".claude-plugin/plugin.json": j(f"{P}/.claude-plugin/plugin.json")["version"],
    ".codex-plugin/plugin.json": j(f"{P}/.codex-plugin/plugin.json")["version"],
    ".cursor-plugin/plugin.json": j(f"{P}/.cursor-plugin/plugin.json")["version"],
    "claude marketplace": j(".claude-plugin/marketplace.json")["plugins"][0]["version"],
    "cursor marketplace metadata": cm["metadata"]["version"],
    "cursor marketplace plugin": cm["plugins"][0]["version"],
    "SKILL.md metadata": re.search(r'^\s+version:\s*"([^"]+)"', fm, re.M).group(1),
}
print("versions consistent:", len(set(v.values())) == 1, v if len(set(v.values())) > 1 else next(iter(v.values())))
for path in sorted(glob.glob(f"{P}/skills/*/SKILL.md")):
    skill = open(path).read()
    fm = skill.split("---")[1]
    d = re.search(r"^description: (.*)$", fm, re.M).group(1)
    keys = re.findall(r"^([a-z-]+):", fm, re.M)
    print(path)
    print("  description chars:", len(d), "(max 1024)", "angle brackets:", any(c in d for c in "<>"))
    print("  frontmatter keys ok:", set(keys) <= {"name", "description", "license", "metadata", "allowed-tools"}, keys)
    print("  lines:", skill.count("\n"), "(max 500)")
EOF
```

Genericity and style (each grep should print nothing):

```bash
git ls-files -co --exclude-standard -z -- plugins | xargs -0 grep -nI '/home/\|/Users/'
grep -rnI $'—\|–' --include='*.md' plugins adapters README.md AGENTS.md CLAUDE.md SECURITY.md CONTRIBUTING.md CHANGELOG.md PRIVACY.md
for f in $P/skills/*/references/*.md; do [ $(wc -l <$f) -gt 100 ] && ! head -12 $f | grep -q '^Covers:' && echo "no Covers line: $f"; done
```

Also check by reading the diff that no vendor-, board-, or product-specific content entered the skill. If `npx` is available and the network is up, `npx skills add . --list` should report three skills.
