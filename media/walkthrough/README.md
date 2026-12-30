# One patch, from failure to proof

A 170-second walkthrough of a Linux clock-divider calculation, recorded from
the [QEMU experiment](../demo/README.md). The film uses terminal excerpts.
Line breaks, indentation, highlighting and timing are set for reading. The
QEMU runs test the helper in a module. The waveform is an illustration.
The last example shows how another engineer can pick up the hardware check.

## Preview and export

Use Node 24, npm and Python 3.9 or newer. From this directory run:

```sh
npm ci
npm run lint
npm run dev
```

Open **Walkthrough** in Remotion Studio. Edit the named sequences in
`src/Composition.tsx`. The timeline uses 30 frames per second at 1920 × 1080.
The bottom 200 pixels in the terminal scenes are reserved for subtitles.

```sh
npm run samples
npm run poster
npm run render
```

The first export downloads Remotion's browser. The output directory is
ignored. Keep voice tracks, raw recordings and private rendering state out
of version control.

| File in `out/` | Content |
| --- | --- |
| `paper.mp4` | Eight-second print study using Geist Serif and Rethink Sans |
| `bench.mp4` | Eight-second pixel study using Space Grotesk and Google Sans Flex |
| `excerpt.mp4` | Fifteen-second introduction |
| `poster.png` | Still from the opening sequence |
| `walkthrough.mp4` | Silent picture master for the narration and subtitles |

## Source and credits

The preparation script reads the six captured results under
[`../demo/captures`](../demo/captures), excerpts the test module, runs the
triage script on a single path and renders the [example handoff](../../examples/handoff.json).
In the film, `$scripts` denotes the development skill's scripts directory.
The underlying GPL-2.0 kernel source and its attribution are described in
the [experiment notes](../demo/README.md). To update results, rerun the
experiment's capture command, inspect the output and check the film framing
before export.

The board drawing and local Geist and Rethink files come from
[the documentation assets](../../docs/assets). The two alternate faces come
from pinned Fontsource packages. Geist Mono sets all commands and output.
The film source stays separate from the skills and adds no runtime packages
to the plugin.
