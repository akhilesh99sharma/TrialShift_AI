// Glossary section of the Methods view (task 11.4, Req 17, 19). Lists every entry of ui/glossary.ts by group.
import { GLOSSARY, GLOSSARY_KEYS, type GlossaryGroup } from "../../ui/glossary";
const GROUPS: GlossaryGroup[] = ["Where to test", "What to select", "What to test next", "Evidence and data"];
/** Usage: `<Glossary />`. Section id `glossary`. Defines "maize" before any entry uses it. */
export function Glossary() {
  return (
    <section id="glossary" aria-labelledby="glossary-title" className="min-w-0 scroll-mt-20">
      <h2 id="glossary-title" className="m-0 text-lg font-bold text-forest outline-none">Glossary</h2>
      <p className="m-0 mt-2 max-w-[70ch] leading-relaxed text-ink-700">
        <strong>Maize</strong> is the same crop as corn. This site uses &quot;maize&quot; in definitions and
        &quot;corn&quot; in plain text.
      </p>
      {GROUPS.map((g) => {
        const keys = GLOSSARY_KEYS.filter((k) => GLOSSARY[k].group === g);
        if (keys.length === 0) return null;
        return (
          <div key={g} className="mt-4">
            <h3 className="m-0 text-xs font-bold uppercase tracking-wide text-ink-700">{g}</h3>
            <dl className="m-0 mt-2 grid max-w-[70ch] gap-2">
              {keys.map((k) => (
                <div key={k} id={`glossary-${k}`} className="min-w-0">
                  <dt className="font-bold text-forest">{GLOSSARY[k].term}</dt>
                  <dd className="m-0 leading-relaxed text-ink-700">{GLOSSARY[k].definition}</dd>
                </div>
              ))}
            </dl>
          </div>
        );
      })}
    </section>
  );
}
