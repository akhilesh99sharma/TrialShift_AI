// Presentational sections of the Overview. They hold story text only; every number is passed in from exports.
import type { ReactNode } from "react";
import type { Manifest } from "../../data/loadExport";
import { EvidenceBadge } from "../../components/EvidenceBadge";
import { NotEvaluatedYet } from "../../components/NotEvaluatedYet";
import { Band, ProvenanceBadgeContext, IconAlert, IconArrow, IconCalendar, IconLayers, IconMap, IconTarget, LogoMark } from "../../ui";
import { Picture } from "../../ui/Picture";
import type { ImageId } from "../../ui/images";

export function SectionIntro({
  eyebrow,
  title,
  id,
  lede,
  tone = "light",
}: {
  eyebrow: string;
  title: string;
  id: string;
  lede?: ReactNode;
  tone?: "light" | "dark";
}) {
  return (
    <header className="mb-6 grid gap-x-12 gap-y-2 lg:mb-5 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] lg:items-end">
      <div className="min-w-0">
        <p className={`eyebrow mb-2 ${tone === "dark" ? "eyebrow-light" : ""}`}>{eyebrow}</p>
        <h2 id={id} className={`display-2 ${tone === "dark" ? "!text-white" : ""}`}>
          {title}
        </h2>
      </div>
      {lede ? (
        <p className={`m-0 min-w-0 text-base leading-relaxed lg:pb-1 ${tone === "dark" ? "text-on-dark" : "text-ink-500"}`}>
          {lede}
        </p>
      ) : null}
    </header>
  );
}

/** "The problem": three formal cards. `shift` and `budget` carry any figure, read from exports by the caller. */
export function ProblemSection({ shift, budget }: { shift: ReactNode; budget: ReactNode }) {
  const cards: { title: string; icon: ReactNode; body: ReactNode }[] = [
    {
      title: "Trial networks were sited for past climate",
      icon: <IconMap />,
      body: "Variety trials sit where they were convenient and productive decades ago. A trial only tells us how a crop behaves in the weather that site has actually sampled.",
    },
    { title: "The climate is shifting", icon: <IconAlert />, body: shift },
    { title: "Testing budgets are limited", icon: <IconCalendar />, body: budget },
  ];
  return (
    <Band tone="alt" labelledBy="problem" id="the-problem">
      <SectionIntro
        eyebrow="Why this matters"
        id="problem"
        title="Why trial networks fall behind"
        lede="Crop varieties are chosen on trial evidence. If the trials do not cover the climates farms will face, the evidence runs out where it is needed."
      />
      <ol className="m-0 grid list-none gap-4 p-0 md:grid-cols-3 md:gap-5">
        {cards.map((c, i) => (
          <li key={c.title} className="flex min-w-0">
            <article className="relative flex w-full min-w-0 flex-col gap-2.5 rounded-[10px] border border-border bg-surface p-5 shadow-card">
              <div className="flex items-center justify-between">
                <span aria-hidden="true" className="icon-chip icon-chip-dark">
                  {c.icon}
                </span>
                <span aria-hidden="true" className="text-sm font-bold tabular-nums tracking-widest text-gold-700">
                  0{i + 1}
                </span>
              </div>
              <h3 className="m-0 text-lg font-bold leading-snug tracking-[-0.015em] text-forest">{c.title}</h3>
              <div className="min-w-0 text-[0.9375rem] leading-relaxed text-ink-700">{c.body}</div>
            </article>
          </li>
        ))}
      </ol>
    </Band>
  );
}

export interface ProductCardData {
  title: string;
  question: string;
  href: string;
  cta: string;
  image: ImageId;
  icon: ReactNode;
  /** A key figure read from an export. `null` shows "Not evaluated yet". */
  figure: { value: string | null; unit: string; caption: string; manifest: Manifest | null };
}

export function PlatformSection({ items }: { items: ProductCardData[] }) {
  return (
    <Band tone="surface" labelledBy="platform-title" id="platform">
      <SectionIntro
        eyebrow="The platform"
        id="platform-title"
        title="Three tools, one question: where should the next trial go?"
        lede="Each tool reads precomputed research results and answers one part of that question."
      />
      <ul className="m-0 grid list-none gap-5 p-0 md:grid-cols-3">
        {items.map((p) => (
          <li key={p.title} className="flex min-w-0">
            <article className="card-rich card-lift flex w-full min-w-0 flex-col overflow-hidden">
              <Picture
                id={p.image}
                alt=""
                sizes="(min-width: 768px) 33vw, 100vw"
                className="h-16 w-full border-b-[3px] border-gold"
              />
              <div className="flex min-w-0 flex-1 flex-col gap-2 p-4">
                <h3 className="m-0 flex items-center gap-2 text-xl font-bold tracking-[-0.015em] text-forest">
                  <span aria-hidden="true" className="text-forest-700">
                    {p.icon}
                  </span>
                  {p.title}
                </h3>
                <p className="m-0 text-[0.9375rem] leading-relaxed text-ink-700">{p.question}</p>
                <div className="mt-auto rounded-lg border border-border-soft bg-ivory p-2.5">
                  <p className="m-0 text-xs font-bold uppercase tracking-[0.08em] text-ink-500">{p.figure.caption}</p>
                  {p.figure.value === null ? (
                    <div className="mt-1">
                      <NotEvaluatedYet />
                    </div>
                  ) : (
                    <p className="m-0 mt-1 flex flex-wrap items-baseline gap-x-2 font-bold text-forest">
                      <span className="text-2xl tabular-nums tracking-[-0.02em]">{p.figure.value}</span>
                      <span className="text-sm font-medium text-ink-500">{p.figure.unit}</span>
                    </p>
                  )}
                  {p.figure.manifest && p.figure.value !== null ? (
                    <p className="m-0 mt-2">
                      <EvidenceBadge manifest={p.figure.manifest} />
                    </p>
                  ) : null}
                </div>
                <a href={p.href} className="btn-primary self-start focus-visible:outline-3 focus-visible:outline-offset-2">
                  {p.cta} <IconArrow className="size-4" />
                </a>
              </div>
            </article>
          </li>
        ))}
      </ul>
    </Band>
  );
}

export interface FindingData {
  title: string;
  /** Headline figure, read from an export. `null` shows "Not evaluated yet". */
  value: string | null;
  unit: string;
  body: ReactNode;
  manifest: Manifest | null;
  provenance: ReactNode;
}

export function FindingsSection({ items }: { items: FindingData[] }) {
  return (
    <Band tone="alt" labelledBy="findings-title" id="findings">
      <SectionIntro
        eyebrow="Results so far"
        id="findings-title"
        title="Key findings, including the negative ones"
        lede="Every figure is read from a result file when the page loads. Where a model did not beat a simple baseline, it says so."
      />
      <ul className="m-0 grid list-none gap-4 p-0 md:grid-cols-2 md:gap-4 xl:grid-cols-4">
        {items.map((f) => (
          <li key={f.title} className="flex min-w-0">
            <article className="flex w-full min-w-0 flex-col gap-3 rounded-[10px] border border-border border-l-4 border-l-forest bg-surface p-4 shadow-card sm:p-5">
              <header className="flex flex-wrap items-start justify-between gap-2">
                <h3 className="m-0 text-base font-bold leading-snug text-forest">{f.title}</h3>
                {f.manifest && f.value !== null ? <EvidenceBadge manifest={f.manifest} /> : null}
              </header>
              {f.value === null ? (
                <NotEvaluatedYet />
              ) : (
                <p className="m-0 flex flex-wrap items-baseline gap-x-2 font-bold leading-none text-forest">
                  <span className="text-[2rem] tabular-nums tracking-[-0.03em]">{f.value}</span>
                  <span className="text-sm font-medium text-ink-500">{f.unit}</span>
                </p>
              )}
              <div className="min-w-0 text-sm leading-relaxed text-ink-700">{f.body}</div>
              {f.provenance ? (
                <div className="mt-auto flex items-center gap-2 text-xs text-ink-500">
                  <ProvenanceBadgeContext.Provider value={!(f.manifest && f.value !== null)}>{f.provenance}</ProvenanceBadgeContext.Provider>
                </div>
              ) : null}
            </article>
          </li>
        ))}
      </ul>
    </Band>
  );
}

export function WhoBand() {
  const facts: { k: string; v: string; icon: ReactNode }[] = [
    { k: "Lead researcher", v: "Akhilesh Sharma", icon: <IconTarget /> },
    { k: "Institution", v: "Cornell University", icon: <IconLayers /> },
    { k: "Context", v: "Semlitz Family Sustainability Fellowship", icon: <IconCalendar /> },
    { k: "Scope", v: "U.S. maize case study", icon: <IconMap /> },
  ];
  return (
    <Band tone="surface" labelledBy="who-title" id="who">
      <div className="grid items-center gap-6 lg:grid-cols-[1.35fr_1fr] lg:gap-10">
        <div className="min-w-0">
          <p className="eyebrow mb-3">Who&apos;s behind this</p>
          <h2 id="who-title" className="display-2">
            An academic research project with its methods in the open
          </h2>
          <p className="mb-0 mt-2 leading-relaxed text-ink-500">
            TrialShift AI is a research case study on U.S. maize, led by Akhilesh Sharma at Cornell University. It is
            not a commercial service. Results are precomputed, labelled by the kind of evidence behind them, and
            documented so that a reviewer can check each claim.
          </p>
        </div>
        <dl className="m-0 grid gap-px overflow-hidden rounded-[10px] border border-border bg-border shadow-card sm:grid-cols-2">
          {facts.map((f) => (
            <div key={f.k} className="grid min-w-0 grid-cols-[auto_1fr] items-start gap-x-3 bg-surface p-4">
              <span aria-hidden="true" className="icon-chip icon-chip-sm row-span-2">
                {f.icon}
              </span>
              <dt className="min-w-0 text-xs font-bold uppercase tracking-[0.08em] text-ink-500">{f.k}</dt>
              <dd className="m-0 mt-0.5 min-w-0 font-semibold leading-snug text-forest">{f.v}</dd>
            </div>
          ))}
        </dl>
      </div>
    </Band>
  );
}

export function CtaBand() {
  return (
    <Band tone="forest" labelledBy="cta-title" id="explore" innerClassName="py-8 sm:py-8">
      <div className="flex flex-col items-start gap-6 md:flex-row md:items-center md:justify-between">
        <div className="flex min-w-0 max-w-2xl items-start gap-4">
          <LogoMark className="hidden size-12 shrink-0 sm:block" />
          <div className="min-w-0">
            <h2 id="cta-title" className="display-2 !text-white">
              See where the trial network falls short
            </h2>
            <p className="mb-0 mt-3 leading-relaxed text-on-dark">
              Pick a scenario, colour the counties by a measure and open one for its profile. Then compare trial
              selections under hypothetical budgets.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-3">
          <a href="#/map" className="btn-gold">
            Explore the Climate Gap Map <IconArrow className="size-4" />
          </a>
          <a href="#/planner" className="btn-ghost">
            See the Trial Planner <IconArrow className="size-4" />
          </a>
        </div>
      </div>
    </Band>
  );
}
