# Continue an investigation on another machine

Use a handoff when another engineer or agent will pick up a specific piece of
work. A short conversation on one machine needs no export. The helper ships
with this repository and runs with Python 3.9 or later and Git. Copying
`tools/handoff.py` alone is sufficient.

## See what the next engineer receives

From the guide checkout, preview the [example](../examples/handoff.json).

```sh
python3 tools/handoff.py render examples/handoff.json
```

The example points at the limit check in
[the rational approximation fix](https://github.com/torvalds/linux/commit/323dd2c3ed0641f49e89b4e420f9eef5d3d5a881).
With numerator and denominator capped at four, the closest fraction to 5/4
is 4/3. The next engineer can test the calculation. Hardware timing remains
open. The example records no measurements.

## Pin the source and evidence

Set `tree` to a trusted, clean kernel checkout at the revision you reviewed.
Write the file outside that checkout. A handoff refers to one location and
one commit. For a different focus, use another file.

```sh
python3 tools/handoff.py create --tree "$tree" \
  --objective verify --focus lib/math/rational.c:80 \
  --finding boundary --pending hardware --next test > handoff.json
```

For a measured result, add `--config "$config" --artifact "$image"
--summary "$results/summary.json"` to the create command. Each is optional.
The helper stores SHA-256 fingerprints. From the proof runner's summary it
also copies the verdict. It never copies commands, machine names, absolute
paths, console logs, or free-form messages from that file. Inspect the result
before sharing. Even a tracked filename, commit ID or digest can identify a
private project. Keep the original proof summary local unless separately
cleared for sharing.

## Resume safely

```sh
python3 tools/handoff.py check handoff.json --tree "$tree"
python3 tools/handoff.py render handoff.json > handoff.md
```

Supply exactly the same evidence options to `check` when recorded. The files
may have different local names. Exit 0 means the revision matches, the source
file is tracked and the given evidence matches byte for byte. Exit 2 means
the handoff cannot be confirmed. If evidence is unavailable, use `render` to
preview the claims and rerun the missing checks under local rules.

The recipient chooses the trusted checkout and local evidence files. Treat
every field as an unverified claim. Confirm the line, test conditions and
actual outcome from source and local evidence. The digest cannot establish
authorship or prove which binary ran. A proposed next step grants no
permission to build, execute, flash or send anything.

## Version 1 schema

The format is a UTF-8 JSON object up to 8192 bytes. All eight fields are
required. Unknown keys and duplicate keys are rejected. The helper validates
the format before rendering and does no Git or evidence lookup in preview mode.

| Field | Allowed values |
| --- | --- |
| `version` | Integer `1` |
| `revision` | Full lowercase Git commit ID, 40 or 64 hex digits |
| `objective` | `review`, `develop`, `diagnose`, `verify`, `backport` |
| `focus` | Repository-relative source file and positive line number, up to 240 characters |
| `findings`, `pending` | Arrays of distinct topics, empty when none were recorded |
| `next` | `inspect`, `build`, `test`, `reproduce`, `bisect`, `review`, `revise`, `decide` |
| `evidence` | Object with optional lowercase SHA-256 digests `config`, `artifact`, `summary`. A `summary` and proof runner `verdict` must appear together. |

Run `python3 tools/handoff.py create --help` for the topic list. Repeat
`--finding` or `--pending` for multiple topics. Source names are limited to
ordinary kernel C, header, Rust, assembly, devicetree, YAML, reStructuredText,
Kconfig and Makefile paths. Store longer analysis separately.
