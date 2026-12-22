// Landing introduction (Requirement 14). No map, chart, KPI strip, tour or /data/ fetch.
// Editorial layout: a full-bleed drone photograph (and, on wide screens, its video) that fades to solid white under the text.
import { useEffect, useState } from "react";
import landingSummary from "virtual:landing-summary";
import { Picture, imageCredit } from "../../ui/Picture";
import { LandingSources } from "./LandingSources";

const FOCUS = "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-forest";
const SERIF = "[font-family:'Iowan_Old_Style','Palatino_Linotype',Palatino,Georgia,serif]";

const VIDEO = `${import.meta.env.BASE_URL}video/drone-corn-plots-900`;

/**
 * Background drone video for wide screens. It is requested only after the page has loaded, from 1024 px, without
 * reduced motion and without Save-Data, so the first load stays one photograph. Muted, looped and decorative
 * (aria-hidden), with a visible Pause / Play button (WCAG 2.2.2). The poster photograph stays underneath.
 */
function useHeroVideo() {
  const [wanted, setWanted] = useState(false);
  const [shown, setShown] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [video, setVideo] = useState<HTMLVideoElement | null>(null);
  useEffect(() => {
    const wide = window.matchMedia?.("(min-width: 64rem)").matches;
    const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const saveData = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData;
    if (!wide || calm || saveData) return;
    let timer = 0;
    const later = () => (timer = window.setTimeout(() => setWanted(true), 600));
    if (document.readyState === "complete") later();
    else window.addEventListener("load", later, { once: true });
    return () => {
      window.removeEventListener("load", later);
      window.clearTimeout(timer);
    };
  }, []);
  const videoNode = wanted ? (
    <video
      ref={setVideo}
      aria-hidden="true"
      tabIndex={-1}
      muted
      loop
      playsInline
      autoPlay
      preload="auto"
      onPlaying={() => {
        setShown(true);
        setPlaying(true);
      }}
      onPause={() => setPlaying(false)}
      className={`landing-video absolute inset-0 h-full w-full object-cover object-[60%_55%] transition-opacity duration-[1600ms] ${shown ? "opacity-100" : "opacity-0"}`}
    >
      <source src={`${VIDEO}.webm`} type="video/webm" />
      <source src={`${VIDEO}.mp4`} type="video/mp4" />
    </video>
  ) : null;
  const button = shown ? (
    <button
      type="button"
      onClick={() => (video && video.paused ? void video.play() : video?.pause())}
      className={`inline-flex min-h-11 cursor-pointer items-center rounded-[3px] border-0 bg-white px-3 text-xs font-semibold text-charcoal hover:bg-ivory ${FOCUS}`}
    >
      {playing ? "Pause video" : "Play video"}
    </button>
  ) : null;
  return { videoNode, button };
}

export function Landing() {
  const { nCounties } = landingSummary;
  const { videoNode, button } = useHeroVideo();
  return (
    <div className="flex flex-col">
      <section aria-labelledby="page-title" className="relative isolate overflow-hidden bg-white lg:flex lg:min-h-[min(60rem,calc(100svh-4rem))] lg:items-center">
        {/* Full-bleed photograph. A white scrim fades it out under the text column (left from 1024 px, bottom below). */}
        <div className="relative h-[16.5rem] overflow-hidden sm:h-[24rem] lg:absolute lg:inset-0 lg:h-auto">
          <Picture
            id="drone-corn-plots"
            priority
            sizes="100vw"
            className="landing-photo absolute inset-0 h-full w-full object-[58%_72%] lg:object-[60%_55%]"
          />
          {videoNode}
          <div aria-hidden="true" className="scrim landing-scrim pointer-events-none absolute inset-0" />
          {/* The button has its own place above the credit, so the credit never moves when the video starts. */}
          <div className="absolute bottom-10 right-4 z-20 hidden lg:block">{button}</div>
          <p className="absolute bottom-3 right-4 m-0 hidden rounded-[3px] bg-white px-2 py-0.5 text-[0.68rem] leading-snug text-ink-700 lg:block">
            Drone footage: {imageCredit("drone-corn-plots")}
          </p>
        </div>
        <div className="shell relative z-10 -mt-14 pb-6 lg:mt-0 lg:py-16">
          <div className="max-w-[36rem]">
            <p className="reveal m-0 text-xs font-semibold uppercase tracking-[0.14em] text-forest-700 sm:tracking-[0.18em]">
              TrialShift AI &middot; U.S. maize research prototype
            </p>
            <h1
              id="page-title"
              data-tour="landing-title"
              tabIndex={-1}
              className={`reveal reveal-d1 m-0 mb-4 mt-3 sm:mb-5 sm:mt-4 text-[clamp(2.35rem,1.2rem+3.8vw,4.75rem)] font-normal leading-[1.02] tracking-[-0.03em] text-charcoal outline-none ${SERIF} [text-wrap:balance]`}
            >
              Field trials for a changing climate.
            </h1>
            <p className="reveal reveal-d2 m-0 max-w-[44ch] text-base leading-relaxed text-ink-700 sm:text-lg">
              Where should you test maize next? TrialShift helps research teams compare {nCounties.toLocaleString("en-US")}{" "}
              U.S. counties and find growing conditions that existing trials rarely cover.
            </p>
            <div className="reveal reveal-d3 mt-6 flex sm:mt-7 flex-wrap items-center gap-x-6 gap-y-2">
              <a
                href="#/map"
                data-tour="landing-primary"
                className={`inline-flex min-h-11 items-center rounded-[3px] bg-charcoal px-5 py-3 font-semibold text-white no-underline hover:bg-forest ${FOCUS}`}
              >
                Explore the climate map
              </a>
              <a
                href="#/planner"
                className={`inline-flex min-h-11 items-center font-semibold text-charcoal underline decoration-1 underline-offset-[6px] hover:text-forest-700 ${FOCUS}`}
              >
                Open trial planner
              </a>
            </div>
            <p className="reveal reveal-d3 m-0 mt-5 max-w-[50ch] sm:mt-6 border-t border-border-soft pt-3 text-sm leading-relaxed text-ink-700">
              Research prototype, U.S. maize case study (maize is the same crop as corn). Model-based results, not advice
              for any farm.{" "}
              <a href="#/overview#data-and-methods" className={`font-semibold text-ink-900 underline underline-offset-4 ${FOCUS}`}>
                Read the limitations
              </a>
              .
            </p>
            <p className="m-0 mt-2 text-[0.68rem] leading-snug text-ink-700 lg:hidden">Drone photo: {imageCredit("drone-corn-plots")}</p>
          </div>
        </div>
      </section>

      <section aria-labelledby="demo-title" className="shell grid gap-3 py-7 md:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)] md:gap-10 md:py-16">
        <div>
          <p className="m-0 text-xs font-semibold uppercase tracking-[0.14em] text-forest-700">Illustrative example</p>
          <h2
            id="demo-title"
            className={`m-0 mt-2 text-[clamp(1.7rem,1.2rem+1.6vw,2.5rem)] font-normal leading-tight tracking-[-0.02em] text-charcoal ${SERIF}`}
          >
            What would one more trial add?
          </h2>
        </div>
        <div>
          <p className="m-0 max-w-[58ch] text-base leading-relaxed text-ink-900 sm:text-lg">
            Imagine you can add one trial next season. Find a climate gap on the map, then use the planner to compare
            candidate counties. Local teams still need to check field access, soils and planting dates.
          </p>
          <ol className="m-0 mt-5 hidden list-none sm:block border-t border-border p-0 text-[0.95rem]">
            <li className="flex gap-4 border-b border-border py-3">
              <span className={`w-6 shrink-0 text-forest-700 ${SERIF}`}>1</span>
              <a href="#/map" className={`text-ink-900 underline underline-offset-4 hover:text-forest-700 ${FOCUS}`}>
                Find a climate gap on the map
              </a>
            </li>
            <li className="flex gap-4 border-b border-border py-3">
              <span className={`w-6 shrink-0 text-forest-700 ${SERIF}`}>2</span>
              <a href="#/planner" className={`text-ink-900 underline underline-offset-4 hover:text-forest-700 ${FOCUS}`}>
                Compare candidate counties in the planner
              </a>
            </li>
          </ol>
        </div>
      </section>

      <LandingSources />
    </div>
  );
}
