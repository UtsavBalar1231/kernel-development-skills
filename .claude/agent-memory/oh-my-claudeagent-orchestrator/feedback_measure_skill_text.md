---
name: feedback-measure-skill-text
description: Skill text that reads well may not be followed; check traces and run the review benchmark before calling a skill change an improvement
metadata:
  type: feedback
---

Judge a change to a skill by a trace and the benchmark, not by how it reads. The first version of `kernel-patch-review` described a multi-pass method; the agent loaded it, read the patch once, and scored exactly like no skill (2026-12-30).

**Why:** the user wants the toolkit measured the way Sashiko measures itself. The failures were invisible in the text: a vague exception ("a patch of a few lines") was used for 200-line patches, and a sensible-sounding last filter ("who does this bother?") made the agent drop bugs that all four readers had found.

**How to apply:**
- Run one case with `claude plugin eval --keep-temp` and read the trace: did each step happen, and where was a known bug lost, at the reader or at the judge?
- Write steps as orders, give every exception a number, and let the output prove the step (a coverage table).
- Never use a benchmark case as an example in the skill text; scan for it before a run.
- Report misses, failed runs, and single-run variance as such. Do not quote a number from a run that has not finished.
- Copy traces before cleaning up temp directories.

Related: [[feedback-kernel-skill-voice]], [[project-kernel-fact-verification]]
