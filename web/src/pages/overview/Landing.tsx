// Responsive field footage backed by the existing image manifest.
import { useEffect, useRef, useState } from "react";
import landingSummary from "virtual:landing-summary";
import { Picture, imageCredit } from "../../ui/Picture";
import { LandingSources } from "./LandingSources";

const FOCUS = "focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-forest";
const SERIF = "ts-display";

const VIDEO = `${import.meta.env.BASE_URL}video/drone-corn-plots-900`;
/** Same format as the Climate map sentence, so the two pages always agree. */
const pct = (x: number) => `${(x * 100).toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;


function useHeroVideo() {
  const node = useRef<HTMLVideoElement>(null);
  const [requested, request] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [shown, setShown] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const save = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData;
    const stop = () => { if (motion.matches) node.current?.pause(); };
    // Mobile, reduced motion and data saver stay on the poster until the visitor presses Play.
    const start = () => {
      if (window.matchMedia("(min-width: 64rem)").matches && !motion.matches && !save) request(true);
    };
    if (document.readyState === "complete") start();
    else window.addEventListener("load", start, { once: true });
    motion.addEventListener("change", stop);
    return () => {
      window.removeEventListener("load", start);
      motion.removeEventListener("change", stop);
    };
  }, []);

  function toggle() {
    const v = node.current;
    if (!v) { request(true); return; }
    if (v.paused) void v.play().catch(() => setPlaying(false));
    else v.pause();
  }

  const videoNode = requested && !failed ? (
    <video ref={node} muted autoPlay playsInline loop aria-hidden="true" tabIndex={-1}
      className={shown ? "landing-video ready" : "landing-video"}
      onPlaying={() => { setPlaying(true); setShown(true); }}
      onPause={() => setPlaying(false)} onError={() => setFailed(true)}>
      <source src={`${VIDEO}.mp4`} type="video/mp4" />
      <source src={`${VIDEO}.webm`} type="video/webm" />
    </video>
  ) : null;
  const button = failed ? null : (
    <button className="ts-play" type="button" onClick={toggle} aria-label={playing ? "Pause video" : "Play video"}>
      <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
        <path d={playing ? "M6 4h4v16H6zM14 4h4v16h-4z" : "M6 3L21 12L6 21Z"} />
      </svg>
      {playing ? "Pause video" : "Play video"}
    </button>
  );
  return { videoNode, button };
}

export function Landing() {
  const { nCounties, projectedPeriod, baselineYears, usableLocations, usableLocationYears, shareAboveWeighted: share } = landingSummary;
  const period = projectedPeriod.replace("-", "\u2013");
  const { videoNode, button } = useHeroVideo();
  return (
    <div className="flex flex-col">
      <section aria-labelledby="page-title" className="ts-hero">
        <div className="ts-media" aria-hidden="true">
          <Picture id="drone-corn-plots" priority sizes="100vw" alt="" className="absolute" />
          {videoNode}
          <div className="scrim" />
        </div>
        <div className="ts-intro">
          <p className="ts-kicker">TrialShift AI &middot; U.S. maize research prototype</p>
          <h1 id="page-title" data-tour="landing-title" tabIndex={-1}>
            Where should we{" "}<em>test maize next?</em>
          </h1>
          <p className="ts-copy">Explore where today’s maize trials miss the growing conditions projected for {projectedPeriod.replace("-", "–")} across {nCounties.toLocaleString("en-US")} U.S. counties, and see what new sites could add.</p>
          <div className="ts-actions">
            <a href="#/map" data-tour="landing-primary">Explore the climate map</a>
            <a href="#/planner">Open trial planner</a>
          </div>
          <p className="ts-limits">
            Research prototype, U.S. maize case study (maize is the same crop as corn). Model-based results, not advice for any farm.{" "}
            <a href="#/overview#data-and-methods">Read the limitations</a>.
          </p>
        </div>
        <div className="ts-baseline">
          <dl aria-label="Study summary">
            <div><dt>U.S. counties</dt><dd>{nCounties.toLocaleString("en-US")}</dd></div>
            <div>
              <dt>Trial locations ({usableLocationYears.toLocaleString("en-US")} location-years)</dt>
              <dd>{usableLocations.toLocaleString("en-US")}</dd>
            </div>
            <div><dt>Production beyond the trial climate cutoff, {baselineYears.join("\u2013")}</dt><dd>{pct(share.observed)}</dd></div>
            <div>
              <dt>Same cutoff, {period} (SSP2-4.5 / SSP5-8.5)</dt>
              <dd>{pct(share.ssp245)} / {pct(share.ssp585)}</dd>
            </div>
          </dl>
          <div className="ts-credit">{button}<small>Drone footage by {imageCredit("drone-corn-plots")}</small></div>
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
            Imagine adding one site to the mid-century trial network. Find a climate gap on the map, then use the planner to compare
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
