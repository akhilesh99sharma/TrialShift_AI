import { GLOSSARY, GLOSSARY_KEYS, type GlossaryGroup } from "./glossary";

const GROUPS: GlossaryGroup[] = ["Where to test", "What to select", "What to test next", "Evidence and data"];

/**
 * Usage: `<Glossary />` on Methods and evidence. Lists every entry of `glossary.ts`, grouped,
 * each with an anchor id `glossary-<key>` so other text can link to a definition. Static prose only.
 */
export function Glossary() {
  return (
    <div className="mt-5 grid gap-6 md:grid-cols-2">
      {GROUPS.map((group) => {
        const keys = GLOSSARY_KEYS.filter((k) => GLOSSARY[k].group === group);
        return (
          <section key={group} aria-labelledby={`glossary-group-${group.replace(/\s+/g, "-")}`}>
            <h3
              id={`glossary-group-${group.replace(/\s+/g, "-")}`}
              className="mb-2 mt-0 text-sm font-semibold uppercase tracking-wider text-teal-text"
            >
              {group}
            </h3>
            <dl className="space-y-3">
              {keys.map((k) => (
                <div
                  key={k}
                  id={`glossary-${k}`}
                  className="rounded-xl border border-border-soft bg-surface p-3 shadow-card"
                >
                  <dt className="text-base font-semibold text-forest">{GLOSSARY[k].term}</dt>
                  <dd className="mt-1 text-sm leading-relaxed text-charcoal-muted">{GLOSSARY[k].definition}</dd>
                </div>
              ))}
            </dl>
          </section>
        );
      })}
    </div>
  );
}
