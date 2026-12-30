import {
  AbsoluteFill,
  Easing,
  Img,
  Sequence,
  Track,
  continueRender,
  delayRender,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { captures } from "./captures";

for (const [name, file] of Object.entries({
  Serif: "GeistSerif-Regular",
  Mono: "GeistMono-Variable",
  Sans: "rethink-sans-latin-wght-normal",
  Grotesk: "space-grotesk-latin-wght-normal",
  Flex: "google-sans-flex-latin-wght-normal",
})) {
  const face = new FontFace(
    name,
    "url(" + staticFile("fonts/" + file + ".woff2") + ")",
  );
  const handle = delayRender("Load " + name);
  document.fonts.add(face);
  face.load().then(() => continueRender(handle));
}

const ink = "#191C19",
  paper = "#F3F0E8",
  red = "#B63820",
  sage = "#A5C8B7",
  orange = "#FC966C";
const ease = {
  extrapolateLeft: "clamp",
  extrapolateRight: "clamp",
  easing: Easing.bezier(0.22, 0.78, 0.28, 1),
} as const;
const base = { backgroundColor: paper, color: ink, fontFamily: "Sans" };
const label = { fontFamily: "Mono", fontSize: 29, letterSpacing: 1 };
const title = {
  fontFamily: "Serif",
  fontSize: 94,
  letterSpacing: -4,
  lineHeight: 1,
};
const pos = (left: number, top: number) => ({
  position: "absolute" as const,
  left,
  top,
});
const Header = ({ no, name }: { no: string; name: string }) => (
  <div
    style={{
      ...pos(104, 76),
      width: 1712,
      borderTop: "3px solid",
      paddingTop: 19,
      display: "flex",
      justifyContent: "space-between",
      ...label,
    }}
  >
    <div>
      <span style={{ color: red }}>{no}</span> &nbsp; / &nbsp; {name}
    </div>
    <div>Kernel Field Guide</div>
  </div>
);

function Wave({
  period,
  y,
  color,
  offset,
}: {
  period: number;
  y: number;
  color: string;
  offset: number;
}) {
  return (
    <path
      d={Array.from(
        { length: 12 },
        (_, i) =>
          "M" +
          (i * period - offset) +
          " " +
          y +
          "h" +
          period / 2 +
          "v-40h" +
          period / 2 +
          "v40",
      ).join("")}
      fill="none"
      strokeWidth={6}
      stroke={color}
      strokeLinejoin="miter"
    />
  );
}

export const Paper = () => {
  const frame = useCurrentFrame(),
    { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={base}>
      <div
        style={{
          ...pos(108, 88),
          width: 1704,
          borderTop: "4px solid",
          paddingTop: 22,
          display: "flex",
          justifyContent: "space-between",
          ...label,
        }}
      >
        <div>Linux kernel development</div>
        <div>Edition 1.0</div>
      </div>
      <div
        style={{
          ...pos(98, 295),
          ...title,
          fontSize: 166,
          lineHeight: 0.96,
          letterSpacing: -9,
        }}
      >
        Kernel
        <br />
        Field Guide
      </div>
      <div style={{ ...pos(110, 710), fontSize: 43, color: red }}>
        One patch, from failure to proof
      </div>
      <div
        style={{
          ...pos(863, 273),
          width: 1020,
          height: 510,
          clipPath:
            "inset(0 " +
            interpolate(frame, [0, 3 * fps], [100, 0], ease) +
            "% 0 0)",
        }}
      >
        <Img src={staticFile("board.svg")} style={{ width: "100%" }} />
      </div>
      <svg width={1704} height={100} style={pos(108, 813)}>
        <Wave
          period={176}
          offset={(176 * (frame % (2 * fps))) / (2 * fps)}
          y={70}
          color={ink}
        />
        <rect
          width={interpolate(frame, [0, 6 * fps], [1704, 0], ease)}
          x={interpolate(frame, [0, 6 * fps], [0, 1704], ease)}
          height={100}
          fill={paper}
        />
      </svg>
    </AbsoluteFill>
  );
};

export const Bench = () => {
  const frame = useCurrentFrame(),
    { fps } = useVideoConfig();
  const step = Math.floor((frame * 10) / fps);
  return (
    <AbsoluteFill style={{ backgroundColor: ink, color: paper }}>
      <div
        style={{
          ...pos(104, 89),
          fontSize: 34,
          fontFamily: "Flex",
          color: sage,
        }}
      >
        Linux kernel development
      </div>
      <div
        style={{
          ...pos(104, 235),
          fontSize: 145,
          fontWeight: 600,
          lineHeight: 1,
          fontFamily: "Grotesk",
          letterSpacing: -7,
        }}
      >
        Kernel
        <br />
        Field Guide
      </div>
      <div style={{ ...pos(108, 615), ...label, color: orange }}>
        EDITION 1.0
      </div>
      <svg
        style={pos(0, 0)}
        viewBox="0 0 240 135"
        width={1920}
        height={1080}
        shapeRendering="crispEdges"
      >
        {Array.from({ length: 12 }, (_, n) => (
          <g key={n} fill={sage}>
            <rect x={144 + 6 * n} y={16} width={3} height={7} />
            <rect x={144 + 6 * n} y={79} width={3} height={7} />
          </g>
        ))}
        <rect x={138} y={23} width={82} height={56} fill={sage} />
        <rect x={140} y={25} width={78} height={52} fill={ink} />
        <rect x={144} y={29} width={4} height={4} fill={orange} />
        <path
          d="M148 59h6V43h11v16h11V43h11v16h11V43h11v16h3"
          fill="none"
          strokeWidth={2}
          stroke={paper}
        />
        {Array.from({ length: 30 }, (_, n) => (
          <rect
            key={n}
            x={149 + 2 * n}
            y={39}
            width={1}
            height={24}
            fill={n === step % 30 ? orange : "none"}
          />
        ))}
        {Array.from({ length: 26 }, (_, n) => (
          <path
            key={n}
            d={"M" + (12 * n - (step % 12)) + " 110h6v-9h6v9"}
            fill="none"
            stroke={orange}
            strokeWidth={2}
          />
        ))}
      </svg>
    </AbsoluteFill>
  );
};

const Scale = () => {
  const f = useCurrentFrame(),
    { fps } = useVideoConfig();
  const first = interpolate(f, [2 * fps, 5 * fps], [0, 1], ease);
  const second = interpolate(f, [8 * fps, 11 * fps], [0, 1], ease);
  return (
    <AbsoluteFill style={base}>
      <Header no="01" name="The divider" />
      <div style={{ ...pos(103, 210), ...title }}>Which ratio is closer?</div>
      <div style={{ ...pos(110, 353), fontSize: 39 }}>
        Numerator and denominator limited to four
      </div>
      <svg style={pos(104, 460)} width={1712} height={430}>
        <path d="M80 200H1640" stroke={ink} strokeWidth={3} />
        {Array.from({ length: 49 }, (_, n) => (
          <path
            key={n}
            d={"M" + (80 + n * 32.5) + " 200v" + (n % 4 === 0 ? 33 : 15)}
            stroke={ink}
            strokeWidth={2}
          />
        ))}
        <g fontFamily="Mono" fontSize={58} textAnchor="middle" fill={ink}>
          <text x={1250} y={125} fill={red}>
            5/4
          </text>
          <path
            d="M1250 143V386"
            stroke={red}
            strokeWidth={4}
            strokeDasharray="9 6"
          />
          <g opacity={first}>
            <text x={80} y={125}>
              1/1
            </text>
            <path d="M80 144V200" stroke={ink} strokeWidth={4} />
            <path d={"M80 266h" + 1170 * first} stroke={ink} strokeWidth={8} />
            <text fontSize={35} y={320} x={665}>
              error 1/4
            </text>
          </g>
          <g opacity={second}>
            <text x={1640} y={125}>
              4/3
            </text>
            <path d="M1640 144V200" stroke={ink} strokeWidth={4} />
            <path
              d={"M1640 266h-" + 390 * second}
              stroke={red}
              strokeWidth={8}
            />
            <text fontSize={35} x={1445} y={320} fill={red}>
              error 1/12
            </text>
          </g>
        </g>
      </svg>
    </AbsoluteFill>
  );
};

type Capture = keyof typeof captures;
const Playback = ({ take }: { take: Capture }) => {
  const f = useCurrentFrame(),
    { fps, durationInFrames } = useVideoConfig();
  const lines = captures[take];
  const size = Math.min(
    49,
    Math.floor(1590 / (0.61 * Math.max(...lines.map((l) => l.length)))),
    Math.floor(528 / lines.length / 1.33),
  );
  return (
    <div
      style={{
        ...pos(104, 316),
        width: 1712,
        height: 562,
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        backgroundColor: ink,
        padding: "0 55px",
        fontFamily: "Mono",
        fontSize: size,
        lineHeight: 1.33,
        whiteSpace: "pre",
      }}
    >
      {lines.map((line, i) => {
        const at =
          i === 0
            ? 0
            : (Math.min(fps * 3, Math.floor(0.22 * durationInFrames)) * i) /
              lines.length;
        const marks: Record<Capture, number[]> = {
          tree: [2, 3, 4],
          triage: [1, 4, 6],
          source: [1, 2, 3],
          control: [2, 4, 7],
          before: [1, 2, 3],
          after: [1, 2, 3],
          proof: [1, 4, 6, 8],
          invalid: [1, 2, 4],
          handoff: [3, 5, 7],
        };
        const phase = Math.floor(
          Math.max(0, (f - 3 * fps) / (durationInFrames - 3 * fps)) *
            marks[take].length,
        );
        const focus =
          durationInFrames > 4 * fps &&
          f >= 3 * fps &&
          marks[take][phase] === i;
        const verdict = /^(SUPPORTED|INVALID)$|^ratio: (FAIL|PASS)$/.test(line);
        const color = verdict
          ? /INVALID|FAIL/.test(line)
            ? orange
            : sage
          : i === 0
            ? sage
            : paper;
        return (
          <div
            key={i}
            style={{
              color,
              boxShadow: focus
                ? "-16px 0 0 #303831,-22px 0 0 " + orange
                : "none",
              background: focus ? "#303831" : "none",
              opacity: f >= at ? 1 : 0,
              minHeight: size * 1.33,
            }}
          >
            {line}
          </div>
        );
      })}
    </div>
  );
};
const Shot = ({
  take,
  no,
  name,
  heading,
}: {
  take: Capture;
  no: string;
  name: string;
  heading: string;
}) => (
  <AbsoluteFill style={base}>
    <Header no={no} name={name} />
    <div style={{ ...pos(102, 181), ...title, fontSize: 86 }}>{heading}</div>
    <Playback take={take} />
  </AbsoluteFill>
);

const Limits = () => {
  const f = useCurrentFrame(),
    { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={base}>
      <Header no="06" name="The handoff" />
      <div style={{ ...pos(102, 290), ...title }}>
        What remains
        <br />
        on the bench?
      </div>
      <div style={{ ...pos(108, 610), fontSize: 42, color: red }}>
        Measure the UART timing.
      </div>
      <Img
        src={staticFile("board.svg")}
        style={{ ...pos(725, 238), width: 1136 }}
      />
      <svg style={pos(1014, 804)} width={733} height={92}>
        <Wave
          offset={(144 * (f % (2 * fps))) / (2 * fps)}
          period={144}
          y={59}
          color={red}
        />
      </svg>
    </AbsoluteFill>
  );
};
const Close = () => (
  <AbsoluteFill style={{ ...base, backgroundColor: ink, color: paper }}>
    <div style={{ ...pos(106, 144), ...label, color: sage }}>
      Linux kernel development &nbsp; / &nbsp; 1.0
    </div>
    <div
      style={{ ...pos(98, 300), ...title, fontSize: 162, letterSpacing: -8 }}
    >
      Kernel Field Guide
    </div>
    <div
      style={{
        ...pos(108, 602),
        fontSize: 42,
        fontFamily: "Mono",
        borderTop: "3px solid",
        paddingTop: 44,
        width: 1698,
      }}
    >
      <span style={{ color: orange }}>$ </span>npx skills add
      UtsavBalar1231/kernel-development-skills
    </div>
  </AbsoluteFill>
);

export const Walkthrough = () => {
  const { fps } = useVideoConfig();
  return (
    <Track name="Walkthrough">
      <Sequence name="Opening" durationInFrames={8 * fps}>
        <Paper />
      </Sequence>
      <Sequence name="Ratio" from={8 * fps} durationInFrames={17 * fps}>
        <Scale />
      </Sequence>
      <Sequence name="Tree" from={25 * fps} durationInFrames={10 * fps}>
        <Shot
          take="tree"
          no="02"
          name="The change"
          heading="Pin both revisions."
        />
      </Sequence>
      <Sequence name="Triage" from={35 * fps} durationInFrames={10 * fps}>
        <Shot
          take="triage"
          no="02"
          name="The change"
          heading="Narrow the search."
        />
      </Sequence>
      <Sequence name="Review" from={45 * fps} durationInFrames={15 * fps}>
        <Shot
          take="source"
          no="03"
          name="Patch review"
          heading="Check the boundary."
        />
      </Sequence>
      <Sequence name="Control" from={60 * fps} durationInFrames={15 * fps}>
        <Shot
          take="control"
          no="03"
          name="Patch review"
          heading="Make failure visible."
        />
      </Sequence>
      <Sequence name="Before" from={75 * fps} durationInFrames={12 * fps}>
        <Shot
          take="before"
          no="04"
          name="The experiment"
          heading="Before the patch"
        />
      </Sequence>
      <Sequence name="After" from={87 * fps} durationInFrames={12 * fps}>
        <Shot
          take="after"
          no="04"
          name="The experiment"
          heading="With the patch"
        />
      </Sequence>
      <Sequence name="Proof" from={99 * fps} durationInFrames={16 * fps}>
        <Shot
          take="proof"
          no="04"
          name="The experiment"
          heading="Run three pairs."
        />
      </Sequence>
      <Sequence name="Invalid" from={115 * fps} durationInFrames={20 * fps}>
        <Shot
          take="invalid"
          no="05"
          name="Negative control"
          heading="Leave the module out."
        />
      </Sequence>
      <Sequence name="Handoff" from={135 * fps} durationInFrames={15 * fps}>
        <Shot
          take="handoff"
          no="06"
          name="The handoff"
          heading="An example handoff"
        />
      </Sequence>
      <Sequence name="Bench check" from={150 * fps} durationInFrames={10 * fps}>
        <Limits />
      </Sequence>
      <Sequence name="Install" from={160 * fps} durationInFrames={10 * fps}>
        <Close />
      </Sequence>
    </Track>
  );
};

export const Excerpt = () => {
  const { fps } = useVideoConfig();
  return (
    <Track name="Excerpt">
      <Sequence name="Title" durationInFrames={4 * fps}>
        <Paper />
      </Sequence>
      <Sequence name="Before" from={4 * fps} durationInFrames={3 * fps}>
        <Shot
          take="before"
          no="01"
          name="The experiment"
          heading="Before the patch"
        />
      </Sequence>
      <Sequence name="After" from={7 * fps} durationInFrames={3 * fps}>
        <Shot
          take="after"
          no="02"
          name="The experiment"
          heading="With the patch"
        />
      </Sequence>
      <Sequence name="Install" from={10 * fps} durationInFrames={5 * fps}>
        <Close />
      </Sequence>
    </Track>
  );
};
