"""Generate the demo corpora from demos/synthesis_spec.yaml with the committed synthesis prompts.

    python scripts/synthesize_docs.py            # both demos
    python scripts/synthesize_docs.py hr         # one demo

Writes demos/<name>/brief.txt and demos/<name>/docs/*. Markdown is rendered to PDF with fpdf2 so the
factory also exercises PDF extraction.
"""

from __future__ import annotations

import csv
import io
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from forgeai.config import ROOT, load_config, load_prompt  # noqa: E402
from forgeai.llm import LLM  # noqa: E402

LATIN = {"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "•": "-", "€": "EUR ", "…": "...", " ": " ", "≤": "<=", "≥": ">=", "×": "x", "‑": "-", "‐": "-", "‒": "-", "−": "-", " ": " ", " ": " ", " ": " ", "​": "", "→": "->", "·": "-"}


def latin(text: str) -> str:
    for k, v in LATIN.items():
        text = text.replace(k, v)
    return text.encode("latin-1", "replace").decode("latin-1")


def md_to_pdf(md: str, path: Path) -> None:
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    pdf.set_margins(18, 18, 18)
    for raw in md.splitlines():
        line = latin(raw.rstrip())
        if not line.strip():
            pdf.ln(3)
            continue
        if line.startswith("# "):
            pdf.set_font("Helvetica", "B", 16)
            pdf.multi_cell(0, 8, line[2:].strip(), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
        elif line.startswith("## ") or line.startswith("### "):
            pdf.set_font("Helvetica", "B", 12)
            pdf.ln(2)
            pdf.multi_cell(0, 7, line.lstrip("#").strip(), new_x="LMARGIN", new_y="NEXT")
        else:
            text = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
            text = re.sub(r"^\s*[-*]\s+", "  - ", text)
            text = text.replace("|", " | ")
            pdf.set_font("Helvetica", "", 10)
            pdf.multi_cell(0, 5, text, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(path))


def synth_demo(llm: LLM, name: str, spec: dict) -> None:
    out = ROOT / "demos" / name
    docs = out / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    (out / "brief.txt").write_text(" ".join(spec["brief"].split()) + "\n", encoding="utf-8")
    system = "You write realistic, internally consistent business documents."
    for d in spec.get("documents", []):
        md = llm.complete(system, load_prompt("synthesis/document", company=spec["company"], title=d["title"], outline=" ".join(d["outline"].split())), stage="synthesis", max_tokens=6000, enforce_budget=False)
        md = md.strip().removeprefix("```markdown").removeprefix("```").removesuffix("```").strip()
        (out / "source_markdown").mkdir(exist_ok=True)
        (out / "source_markdown" / (Path(d["file"]).stem + ".md")).write_text(md + "\n", encoding="utf-8")
        ext = Path(d["file"]).suffix.lower()
        if ext == ".pdf":
            md_to_pdf(md, docs / d["file"])
        elif ext == ".txt":  # plain text: strip Markdown syntax
            plain = re.sub(r"^#+\s*", "", md, flags=re.M)
            plain = re.sub(r"\*\*(.+?)\*\*", r"\1", plain)
            (docs / d["file"]).write_text(plain + "\n", encoding="utf-8")
        else:
            (docs / d["file"]).write_text(md + "\n", encoding="utf-8")
        print(f"  wrote {docs / d['file']} ({len(md.split())} words)")
    if "csv" in spec:
        c = spec["csv"]
        text = llm.complete(system, load_prompt("synthesis/csv", company=spec["company"], columns=", ".join(c["columns"]), rows=c["rows"], outline=" ".join(c["outline"].split())), stage="synthesis", max_tokens=8000, enforce_budget=False)
        text = text.strip().removeprefix("```csv").removeprefix("```").removesuffix("```").strip()
        rows = list(csv.reader(io.StringIO(text)))
        header = [h.strip() for h in rows[0]]
        if header != c["columns"]:
            raise SystemExit(f"CSV header mismatch: {header}")
        good = [r for r in rows[1:] if len(r) == len(header)]
        with open(docs / c["file"], "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows([[x.strip() for x in r] for r in good])
        print(f"  wrote {docs / c['file']} ({len(good)} rows)")


def render_only(names: list[str]) -> None:
    """Re-render PDFs from the saved source markdown (no LLM calls)."""
    for n in names:
        src = ROOT / "demos" / n / "source_markdown"
        for md in sorted(src.glob("*.md")):
            target = ROOT / "demos" / n / "docs" / (md.stem + ".pdf")
            if target.exists():
                md_to_pdf(md.read_text(encoding="utf-8"), target)
                print(f"  re-rendered {md.stem}.pdf")


def main() -> None:
    spec = yaml.safe_load((ROOT / "demos" / "synthesis_spec.yaml").read_text(encoding="utf-8"))
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    names = args or list(spec)
    if "--render-only" in sys.argv:
        render_only(names)
        return
    cfg = load_config(overrides={"cache": False})
    llm = LLM(cfg)
    for n in names:
        print(f"Synthesizing demo '{n}'")
        synth_demo(llm, n, spec[n])


if __name__ == "__main__":
    main()
