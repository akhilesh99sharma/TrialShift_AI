// Readable document links for the Methods view (task 11.5, Req 19).
// Only files tracked at HEAD and not excluded by .gitignore are linked (checked with `git ls-tree HEAD` and
// `git check-ignore`). Anything else is shown as a name with the note "local project document".
export const REPO_BLOB = "https://github.com/akhilesh99sharma/TrialShift_AI/blob/main/";
export interface ProjectDoc {
  readonly label: string;
  readonly what: string;
  /** Repository path. Null for a local-only document, which is shown without a link. */
  readonly path: string | null;
}
export const DOCS = {
  showcaseMethods: { label: "Showcase methods", path: "docs/showcase_methods.md", what: "methods, glossary, evidence register, limitations, credits" },
  methodology: { label: "Methodology", path: "docs/methodology.md", what: "full method description" },
  dataCatalog: { label: "Data catalog", path: "docs/data_catalog.md", what: "data sources and releases" },
  limitations: { label: "Limitations", path: "docs/limitations.md", what: "project limitations" },
  decisionLog: { label: "Decision log", path: "docs/decision_log.md", what: "dated log of every consequential choice" },
  ipRegister: { label: "Licence and redistribution register", path: "docs/IP_REGISTER.md", what: "licence and redistribution status" },
  sourceFiles: { label: "Source data licence files", path: null, what: "third-party licence texts (docs/source is not published)" },
  outputs: { label: "Run outputs", path: null, what: "full run outputs (outputs/ is not published; the site reads copied exports)" },
} as const satisfies Record<string, ProjectDoc>;
export const DOC_LIST: readonly ProjectDoc[] = Object.values(DOCS);
const LINK = "font-semibold text-forest-700 underline underline-offset-2";
/** Usage: `<DocLink doc={DOCS.limitations} />`. A link when the file is public, else the name and a note. */
export function DocLink({ doc }: { doc: ProjectDoc }) {
  if (doc.path === null) {
    return (
      <span>
        {doc.label} <span className="text-ink-700">(local project document)</span>
      </span>
    );
  }
  return (
    <a href={REPO_BLOB + doc.path} target="_blank" rel="noopener noreferrer" className={`${LINK} sm:whitespace-nowrap`}>
      {doc.label} <span className="sr-only">(opens in a new tab)</span>
    </a>
  );
}
/** Usage: `<DocumentList />`. Every project document with its label and a one-line description. */
export function DocumentList() {
  return (
    <ul className="m-0 grid list-none gap-1 p-0 text-sm leading-relaxed text-ink-700" aria-label="Project documents">
      {DOC_LIST.map((d) => (
        <li key={d.label}>
          <DocLink doc={d} /> <span>: {d.what}</span>
        </li>
      ))}
    </ul>
  );
}
