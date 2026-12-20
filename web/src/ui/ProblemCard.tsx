import type { ReactNode } from "react";
import { Band } from "./Layout";
import { IconAlert, IconCompass, IconTarget } from "./icons";

/**
 * Usage: `<ProblemCard title="The problem" icon={<IconAlert />}>Two or three plain sentences.</ProblemCard>`
 * One opener card: icon tile, heading (`h2`) and short text. Define a term in the text or put an `InfoTip` beside it.
 */
export function ProblemCard({ title, icon, children }: { title: string; icon: ReactNode; children: ReactNode }) {
  return (
    <article className="flex min-w-0 flex-col gap-2 rounded-[10px] border border-border bg-surface p-4 shadow-card">
      <div className="flex items-center gap-3">
        <span aria-hidden="true" className="icon-chip">
          {icon}
        </span>
        <h2 className="m-0 text-lg font-bold leading-tight tracking-[-0.015em] text-forest">{title}</h2>
      </div>
      <div className="min-w-0 text-[0.9rem] leading-normal text-ink-700">{children}</div>
    </article>
  );
}

/**
 * Usage: `<ProblemCards problem={...} answers={...} howTo={...} />`
 * The three opener blocks every page shows under its hero, as three columns from 768 px and one column below:
 * "The problem", "What this page answers" and "How to use it" (Req 25.4). Full-bleed off-white band, contained grid.
 */
export function ProblemCards({
  problem,
  answers,
  howTo,
  tone = "alt",
}: {
  problem: ReactNode;
  answers: ReactNode;
  howTo: ReactNode;
  tone?: "surface" | "alt";
}) {
  return (
    <Band tone={tone} label="About this page" innerClassName="py-5 sm:py-6">
      <div className="grid gap-4 md:grid-cols-3 md:gap-5">
        <ProblemCard title="The problem" icon={<IconAlert />}>
          {problem}
        </ProblemCard>
        <ProblemCard title="What this page answers" icon={<IconTarget />}>
          {answers}
        </ProblemCard>
        <ProblemCard title="How to use it" icon={<IconCompass />}>
          {howTo}
        </ProblemCard>
      </div>
    </Band>
  );
}
