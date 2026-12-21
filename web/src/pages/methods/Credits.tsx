// Credits and photo register of the Methods view (task 11.3, Req 17, 19). Read from the existing photo manifest.
// Anchor: #credits.
import { IMAGES } from "../../ui/images";
import { DOCS, DocLink } from "./documents";

/** Licence name without its parenthetical, so the list stays compact. */
const shortLicence = (s: string) => s.replace(/\s*\(.*$/, "");

/** Usage: `<Credits />`. Section with anchor id `credits`. */
export function Credits() {
  return (
    <section id="credits" aria-labelledby="credits-title" className="min-w-0 scroll-mt-20">
      <h2 id="credits-title" className="m-0 text-lg font-bold text-forest">Photo credits</h2>
      <p className="m-0 mt-2 text-sm leading-relaxed text-ink-700">
        Every photograph is stored locally under a public-domain or free licence. Full table in <DocLink doc={DOCS.showcaseMethods} />.
      </p>
      <ul className="m-0 mt-3 grid list-none gap-x-6 gap-y-1 p-0 text-sm sm:grid-cols-2 lg:grid-cols-3">
        {IMAGES.map((c) => (
          <li key={c.id} className="min-w-0 break-words">
            <a href={c.source_url} target="_blank" rel="noopener noreferrer" className="link-quiet font-semibold">
              {c.id.replace(/-/g, " ")}
            </a>
            : {c.author}, {shortLicence(c.licence)}
          </li>
        ))}
      </ul>
    </section>
  );
}
