import { Composition } from "remotion";
import { Paper, Bench, Walkthrough, Excerpt } from "./Composition";

export const RemotionRoot = () => (
  <>
    <Composition
      id="Walkthrough"
      component={Walkthrough}
      fps={30}
      width={1920}
      height={1080}
      durationInFrames={5100}
    />
    <Composition
      id="Paper"
      component={Paper}
      fps={30}
      width={1920}
      height={1080}
      durationInFrames={240}
    />
    <Composition
      id="Bench"
      component={Bench}
      fps={30}
      width={1920}
      height={1080}
      durationInFrames={240}
    />
    <Composition
      id="Excerpt"
      component={Excerpt}
      fps={30}
      width={1920}
      height={1080}
      durationInFrames={450}
    />
  </>
);
