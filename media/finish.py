"""Export timed subtitles, transcript and both release cuts from media/."""

from __future__ import annotations

import json
import subprocess
import textwrap
from pathlib import Path


def stamp(ms, separator):
    minutes, rest = divmod(ms, 60000)
    seconds, millis = divmod(rest, 1000)
    return f"00:{minutes:02}:{seconds:02}{separator}{millis:03}"


def main():
    root = Path(__file__).resolve().parent
    cues = json.loads((root / "captions.json").read_text())
    previous = 0
    transcript = ["# One patch, from failure to proof"]
    sections = iter([(0, "The divider"), (25000, "The revision"), (45000, "The review"),
                     (75000, "The experiment"), (115000, "The control"),
                     (135000, "The handoff"), (160000, "Installation")])
    mark = next(sections)
    for cue in cues:
        if not previous <= cue["startMs"] < cue["endMs"] <= 170000:
            raise ValueError(cue)
        previous = cue["endMs"]
        if mark and cue["startMs"] >= mark[0]:
            seconds = mark[0] // 1000
            transcript.append(f"## {seconds // 60}:{seconds % 60:02} {mark[1]}")
            transcript.append("")
            mark = next(sections, None)
        transcript[-1] = (transcript[-1] + " " + cue["text"]).strip()
    (root / "transcript.md").write_text("\n\n".join(transcript).strip() + "\n")
    for ext, separator in (("srt", ","), ("vtt", ".")):
        lines = ["WEBVTT", ""] if ext == "vtt" else []
        for index, cue in enumerate(cues, 1):
            start, end = (stamp(cue[key], separator) for key in ("startMs", "endMs"))
            lines.extend([str(index), f"{start} --> {end}", textwrap.fill(cue["text"], 46), ""])
        (root / f"en.{ext}").write_text("\n".join(lines) + "\n")
    (root / "out").mkdir(exist_ok=True)
    sources = ["ffmpeg", "-v", "error", "-y", "-i", "walkthrough/out/walkthrough.mp4",
               "-i", "narration.m4a"]
    audio = ["-map", "0:v", "-map", "1:a", "-c:a", "copy", "-movflags", "+faststart"]
    subprocess.run(sources + ["-i", "en.srt", *audio, "-map", "2:s", "-c:v", "copy",
                              "-c:s", "mov_text", "-metadata:s:s:0", "language=eng",
                              "out/field-guide.mp4"], cwd=root, check=True)
    style = ("FontName=Rethink Sans,FontSize=14,MarginV=10,BorderStyle=3,"
             "OutlineColour=&H001B201C,Outline=2,Shadow=0")
    subprocess.run(sources + audio + ["-vf", f"subtitles=en.srt:fontsdir=../docs/assets/fonts:force_style='{style}'",
                                      "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                                      "-threads", "6", "out/field-guide-captioned.mp4"],
                   cwd=root, check=True)


if __name__ == "__main__":
    main()
