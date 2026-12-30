# Sashiko, the review bot on the kernel lists

Covers: what it is; run it before you send; find its report on your series;
answer it; what it does not see.

## What it is

[Sashiko](https://github.com/sashiko-dev/sashiko) reads patches posted
to participating lists. Its reports are leads. Check each claim against
the posted revision.

Networking asks authors to run such a review before posting, to look up the
result after posting, and to answer it on the list
(`Documentation/process/maintainer-netdev.rst`, since v7.3). Allow 24 hours for
netdev reports. On older trees check current list policy. KVM/arm64 wants
bot findings answered like any other review (`maintainer-kvm-arm64.rst`).

## Run it before you send

```bash
cargo install sashiko
sashiko init                        # writes ~/.config/sashiko.toml
sashiko review HEAD~3..HEAD         # inside the kernel tree
sashiko review --cheap              # one combined pass, for a first look
sashiko review --docs <datasheets>  # lets the hardware pass look up registers
```

- It needs a model. `[ai] provider = "claude-cli"` uses a signed-in Claude Code
  and no API key; others are in `docs/llm-providers.md` of its repository.
- A review can consume model usage and send code to the provider. Get
  explicit approval before running it. Exclude private material and check
  permission separately for any supporting documents.
- `--resume` continues a run that a rate limit cut off.

## Find its report on your series

- Mail: lists that have opted in get the review as a reply. Many others,
  linux-media and linux-iio for example, get no mail to the author, so silence
  means nothing. Policy per list: `projects/linux/mailing_lists.toml` in its
  repository.
- Web: search the subject on <https://sashiko.dev>. The page shows findings
  with a severity, and the log shows what each pass ruled out. Read that part
  as well when your patch is delicate.
- If the patch failed to apply, check the base first. Send with
  `git format-patch --base=<commit>` so the mail carries `base-commit:`.

## Answer it

Trace each finding to the code and actively try to disprove it. Do not start
from "the bot is wrong", and do not change code to please it either.

- Real and new: fix it in the next version, name the finding in the changelog,
  and look for the same pattern in the rest of the series. Test the case it
  describes, not only the case you had. A fix it triggered gets a review of its
  own.
- Real and older than your patch: say so. It does not block the series; offer a
  separate patch if you want to.
- Wrong: answer with the line of code that makes it wrong. That helps the next
  reader, and the project tunes its prompts from such replies.
- Do not post a new version within a day for this alone. Human reviewers have
  not had their turn yet, and the bot itself holds back on quick respins.

Write the reply for the user to send. Never send it yourself.

## What it does not see

It has the source tree and the patch. It has no board, no schematic, and no
test results, so wrong voltages, swapped pins, and missing delays pass unless
the tree itself contradicts them. "No findings" is not a `Reviewed-by:` or a
`Tested-by:`, and does not go into a cover letter as one.
