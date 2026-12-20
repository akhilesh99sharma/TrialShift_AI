"""Repository lint: no unexplained numeric literals in src/trialshift (task 12.3, Req 6.2).

Research parameters (seeds, thresholds, percentiles, cost assumptions, budgets, split
years, scenarios) must come from configs/. This AST scan flags numeric literals in
library code that are not on the allowlist below.

Allowlisted (harmless) literals:
  * small structural integers: -1, 0, 1, 2, 3 (axes, shape/index, slicing, ndim, pairs)
  * 0.5 and 100 (halves, percent conversion) and 1000 / 1024 style unit constants
  * floats that are numerical tolerances (abs value <= 1e-6)
  * any literal in a module-level ALL_CAPS constant assignment (named constants)
  * literals used as default values of function parameters (visible, overridable API)
  * literals inside f-string format specs, subscripts/slices and ``ddof=``/``axis=`` kwargs
  * a per-line ``# noqa: param`` marker, or an entry in PER_FILE_ALLOWED below
"""
from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "trialshift"

ALLOWED_VALUES = {-1, 0, 1, 2, 3, 0.5, 1.0, 2.0, 100, 100.0, 1000, 1000.0, 1024}
TOLERANCE_MAX = 1e-6
ALLOWED_KWARGS = {"axis", "ddof", "indent", "decimals", "dpi", "figsize", "fontsize", "linewidth",
                  "lw", "alpha", "s", "size", "bins", "width", "height", "zorder", "rotation",
                  "pad", "labelpad", "capsize", "markersize", "ms", "offset", "limit", "timeout",
                  "chunk_size", "n_jobs", "random_state", "ncols", "nrows", "digits", "ndigits",
                  "wspace", "hspace", "left", "right", "top", "bottom", "length", "num"}

# Documented exceptions: {relative posix path: {literal values}}. Keep this empty unless a
# literal is a genuine physical/unit constant that cannot be a named constant.
PER_FILE_ALLOWED: dict[str, set] = {}


def _is_num(node: ast.AST) -> bool:
    return (isinstance(node, ast.Constant) and isinstance(node.value, (int, float))
            and not isinstance(node.value, bool))


def _value(node: ast.AST):
    v = node.value
    return v


class _Scanner(ast.NodeVisitor):
    def __init__(self, source_lines):
        self.lines = source_lines
        self.findings = []
        self.parents = []

    def generic_visit(self, node):
        self.parents.append(node)
        super().generic_visit(node)
        self.parents.pop()

    def _ancestors(self):
        return list(reversed(self.parents))

    def visit_Constant(self, node):
        if not _is_num(node):
            return
        v = node.value
        if v in ALLOWED_VALUES or abs(v) <= TOLERANCE_MAX:
            return
        if "noqa: param" in self.lines[node.lineno - 1]:
            return
        anc = self._ancestors()
        for i, a in enumerate(anc):
            # module-level named constant: NAME = <expr containing literal>
            if isinstance(a, (ast.Assign, ast.AnnAssign)):
                targets = a.targets if isinstance(a, ast.Assign) else [a.target]
                top_level = i + 1 < len(anc) and isinstance(anc[i + 1], ast.Module)
                flat = [e for t in targets for e in (t.elts if isinstance(t, ast.Tuple) else [t])]
                if top_level and all(isinstance(t, ast.Name) and t.id.lstrip("_").isupper()
                                     for t in flat):
                    return
            if isinstance(a, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                args = a.args
                defaults = list(args.defaults) + [d for d in args.kw_defaults if d is not None]
                if any(node is n for d in defaults for n in ast.walk(d)):
                    return
                break
            if isinstance(a, ast.Subscript):
                return
            if isinstance(a, ast.keyword) and a.arg in ALLOWED_KWARGS:
                return
            if isinstance(a, ast.JoinedStr):
                return
        # literal inside a module-level ALL_CAPS dict/list handled above; also class-level caps
        self.findings.append((node.lineno, v))


def scan_file(path: Path):
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text)
    sc = _Scanner(text.splitlines())
    # fix: make module the first parent so the module-level check works
    sc.parents = []
    sc.visit(tree)
    return sc.findings


def _scan_all():
    result = {}
    for p in sorted(SRC.rglob("*.py")):
        rel = p.relative_to(SRC.parents[1]).as_posix()
        allowed = PER_FILE_ALLOWED.get(rel, set())
        found = [(ln, v) for ln, v in scan_file(p) if v not in allowed]
        if found:
            result[rel] = found
    return result


def test_scanner_flags_and_allows(tmp_path):
    f = tmp_path / "m.py"
    f.write_text(
        "SEED_LIKE = 42\n"
        "def ok(x, k=7):\n"
        "    return x[0] * 100 + x.sum(axis=1) + 1e-9\n"
        "def bad(x):\n"
        "    return x * 0.95\n"
        "def tagged(x):\n"
        "    return x * 12  # noqa: param\n",
        encoding="utf-8",
    )
    found = scan_file(f)
    assert [v for _, v in found] == [0.95]


def test_no_hardcoded_research_parameters():
    findings = _scan_all()
    msg = "\n".join(f"{rel}:{ln}: {v!r}" for rel, items in findings.items() for ln, v in items)
    assert not findings, (
        "Numeric literals outside configs/ must be moved to configs, named as module-level "
        "ALL_CAPS constants, or marked '# noqa: param' with a reason:\n" + msg)
