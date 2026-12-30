# One patch, from failure to proof

A divider needs a ratio of 5/4, but neither field can exceed four. Follow
a Linux fix from the calculation through three paired QEMU runs, then
see what happens when the test module never loads.

[Watch with captions](../docs/walkthrough.mp4) · [Transcript](transcript.md) · [English subtitles](en.vtt) · [Experiment](demo/README.md)

The [walkthrough project](walkthrough/README.md) renders the silent picture
and both motion studies from local assets. It typesets excerpts of recorded
commands and output. The handoff illustrates a follow-up for the bench.
The experiment measures the kernel calculation only.

After rendering the picture, run `python3 media/finish.py` from the project
root. It uses the included English narration, timed captions and FFmpeg with
libass and libx264. It replaces the two exports in `media/out/` and updates
the transcript, WebVTT and SRT files. The first MP4 has selectable English
subtitles. The captioned edition keeps them visible in players that discard
subtitle tracks. Both run 2 minutes 50 seconds at 1080p30.

After reviewing the render, copy `media/out/field-guide-captioned.mp4` to
`docs/walkthrough.mp4` for offline playback. The video stays outside the plugin.
