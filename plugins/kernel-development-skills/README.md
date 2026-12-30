# Kernel Field Guide

Three independent skills for Linux kernel development. Start your agent in a
trusted kernel tree and give it a concrete question and a revision to inspect.

| Skill | Example request |
| --- | --- |
| `kernel-development-skills` | “My I2C device stopped probing. Compare the running devicetree with the DTS change before touching the driver.” |
| `kernel-patch-review` | “Review HEAD~3..HEAD. Trace the error paths and tell me which intermediate commits still need a build.” |
| `kernel-prove-fix` | “Run the same test before and after this fix. Reject any run that never reached the trigger.” |

## Install

```bash
claude plugin marketplace add UtsavBalar1231/kernel-development-skills
claude plugin install kernel-development-skills@kernel-development-skills
```

See the [repository guide](https://github.com/UtsavBalar1231/kernel-development-skills#install)
for other agents and single-skill installs. Keep the scripts and references
beside their skill when copying a directory manually. The helpers require
Python 3.9 or newer. The trial runner uses a POSIX shell.

## Keep the investigation focused

Ask for one symbol, one path or one symptom first. Review starts with one
reviewer. Explicit deep review can use up to four readers when your host
permits delegation. Use `--brief` with the triage, API, series or proof helper
for a short result. Keep full test logs locally for follow-up.

The skills have no telemetry. Your agent's provider may receive tool output.
Only run reviewed test commands and trusted helpers. They can access files
and the network. Commands and logs from the trial runner may contain private
information. See the [privacy guide](https://github.com/UtsavBalar1231/kernel-development-skills/blob/main/PRIVACY.md).

## License

MIT. See [LICENSE](LICENSE). The review benchmark includes
[Apache-2.0 material](evals/review/README.md).
