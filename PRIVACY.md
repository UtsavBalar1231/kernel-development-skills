# Privacy policy

Kernel Field Guide (`kernel-development-skills`) is a set of instructions and
local Python helpers. The plugin has no telemetry, server or account.

- The instructions are read by the coding agent you run, on your machine or in
  your agent's environment. What that agent and its model provider do with your
  data is governed by their own privacy policies.
- Static checks read the supplied tree and Git history. Optional
  `--checkpatch` executes local Perl and helper scripts. Test commands in
  `prove_fix.py` run via a shell with the caller's permissions. They can read
  other files, change devices or contact remote systems including SSH hosts.
- The indexer and proof runner store output under the XDG cache directory
  (normally `~/.cache/kernel-development-skills/`) or the specified output
  directory. Proof summaries include full commands and logs may contain
  sensitive data. Avoid secrets in command lines and review logs before sharing.
- `kernel-patch-review` can point your agent at Sashiko, a separate review tool
  that sends patches to a model provider. Nothing is sent unless you install
  and run it.
- Optional handoffs include a revision, source locations and any selected
  evidence fingerprints. Review these identifiers before sharing. No plugin
  service uploads results or monitors model usage.
- Installers such as `npx skills` may send anonymous install counts to their own
  services; see their documentation to opt out (for example
  `DISABLE_TELEMETRY=1`).

Questions: open an issue at
https://github.com/UtsavBalar1231/kernel-development-skills/issues.
