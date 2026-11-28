"""Document loading and chunking.

Supported: .pdf, .md, .txt, .csv, .json, .html/.htm, .docx. Unknown files are listed as skipped so
the requirements stage can report them instead of silently ignoring them.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

SUPPORTED = {".pdf", ".md", ".txt", ".csv", ".json", ".html", ".htm", ".docx"}


@dataclass
class Document:
    id: str  # file name, used as the citation key
    path: Path
    kind: str
    text: str
    table: list[dict] | None = None  # rows for CSV files
    columns: list[str] | None = None
    sha256: str = ""

    @property
    def words(self) -> int:
        return len(self.text.split())


@dataclass
class Chunk:
    id: str  # "<doc_id>#<n>"
    doc_id: str
    text: str
    position: int = 0
    meta: dict = field(default_factory=dict)


def _read_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages = []
    for i, page in enumerate(reader.pages, 1):
        t = page.extract_text() or ""
        pages.append(t.strip())
    return "\n\n".join(p for p in pages if p)


def _read_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", "ignore")
    xml = re.sub(r"</w:p>", "\n\n", xml)
    xml = re.sub(r"<[^>]+>", "", xml)
    return re.sub(r"\n{3,}", "\n\n", xml).strip()


def _read_html(path: Path) -> str:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    raw = re.sub(r"(?is)<(script|style).*?</\1>", "", raw)
    raw = re.sub(r"(?i)</(p|div|h\d|li|tr)>", "\n\n", raw)
    return re.sub(r"<[^>]+>", "", raw).strip()


def _csv_to_text(rows: list[dict], columns: list[str]) -> str:
    lines = [f"Table with columns: {', '.join(columns)} ({len(rows)} rows)."]
    for r in rows:
        lines.append("; ".join(f"{c}: {r.get(c, '')}" for c in columns))
    return "\n".join(lines)


def load_document(path: Path) -> Document:
    ext = path.suffix.lower()
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()[:16]
    table = columns = None
    if ext == ".pdf":
        text = _read_pdf(path)
    elif ext == ".docx":
        text = _read_docx(path)
    elif ext in (".html", ".htm"):
        text = _read_html(path)
    elif ext == ".csv":
        decoded = data.decode("utf-8-sig", errors="ignore")
        reader = csv.DictReader(io.StringIO(decoded))
        columns = [c.strip() for c in (reader.fieldnames or [])]
        table = [{(k or "").strip(): (v or "").strip() for k, v in row.items()} for row in reader]
        text = _csv_to_text(table, columns)
    elif ext == ".json":
        text = json.dumps(json.loads(data.decode("utf-8", errors="ignore")), indent=1)
    else:
        text = data.decode("utf-8", errors="ignore")
    text = re.sub(r"[ \t]+", " ", text).strip()
    return Document(id=path.name, path=path, kind=ext.lstrip("."), text=text, table=table, columns=columns, sha256=sha)


def load_folder(folder: str | Path) -> tuple[list[Document], list[str]]:
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"document folder not found: {folder}")
    docs, skipped = [], []
    for p in sorted(folder.rglob("*")):
        if not p.is_file() or p.name.startswith("."):
            continue
        if p.suffix.lower() not in SUPPORTED:
            skipped.append(f"{p.name} (unsupported type)")
            continue
        try:
            d = load_document(p)
        except Exception as e:  # a broken file must not kill the run; it gets reported
            skipped.append(f"{p.name} (failed to read: {e})")
            continue
        if not d.text.strip():
            skipped.append(f"{p.name} (no extractable text - scanned PDF?)")
            continue
        docs.append(d)
    return docs, skipped


def _split_paragraphs(text: str) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    out = []
    for p in paras:
        # Very long paragraphs (e.g. PDF text without blank lines) get split on sentences.
        if len(p.split()) > 250:
            out.extend(s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", p) if s.strip())
        else:
            out.append(p)
    return out


def chunk_document(doc: Document, chunk_size: int = 180, overlap: int = 40, rows_per_chunk: int = 8) -> list[Chunk]:
    """Word-based chunking that respects paragraph boundaries; CSVs are chunked by row groups."""
    chunks: list[Chunk] = []
    if doc.table is not None and doc.columns:
        header = f"[{doc.id}] columns: {', '.join(doc.columns)}"
        for i in range(0, len(doc.table), rows_per_chunk):
            rows = doc.table[i : i + rows_per_chunk]
            body = "\n".join("; ".join(f"{c}: {r.get(c, '')}" for c in doc.columns) for r in rows)
            chunks.append(Chunk(f"{doc.id}#{len(chunks)}", doc.id, f"{header}\n{body}", len(chunks), {"rows": [i, i + len(rows)]}))
        return chunks

    paras = _split_paragraphs(doc.text)
    buf: list[str] = []
    for para in paras:
        words = para.split()
        if buf and len(buf) + len(words) > chunk_size:
            chunks.append(Chunk(f"{doc.id}#{len(chunks)}", doc.id, " ".join(buf), len(chunks)))
            buf = buf[-overlap:] if overlap else []
        buf.extend(words)
        while len(buf) > chunk_size * 1.5:  # a single huge paragraph
            chunks.append(Chunk(f"{doc.id}#{len(chunks)}", doc.id, " ".join(buf[:chunk_size]), len(chunks)))
            buf = buf[chunk_size - overlap :]
    if buf:
        chunks.append(Chunk(f"{doc.id}#{len(chunks)}", doc.id, " ".join(buf), len(chunks)))
    return chunks


def chunk_corpus(docs: list[Document], chunk_size: int = 180, overlap: int = 40) -> list[Chunk]:
    out: list[Chunk] = []
    for d in docs:
        out.extend(chunk_document(d, chunk_size, overlap))
    return out


def normalize(text: str) -> str:
    """Lowercase, unify quotes/dashes/whitespace - used for verbatim-evidence checks."""
    t = text.lower()
    t = t.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    for dash in ("‐", "‑", "‒", "–", "—", "−"):  # all hyphen/dash variants
        t = t.replace(dash, "-")
    t = t.replace(" ", " ").replace(" ", " ").replace("≤", "<=").replace("≥", ">=")
    t = re.sub(r"[^\w%$£€.,:/'\-\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def contains_verbatim(haystack: str, needle: str) -> bool:
    n = normalize(needle).strip(" .,:;")
    return bool(n) and n in normalize(haystack)


def contains_near_verbatim(haystack: str, needle: str, threshold: float = 0.88) -> bool:
    """Verbatim, or a window of the haystack whose token sequence matches the quote >= threshold.
    Tolerates PDF extraction artefacts (dropped symbols, re-wrapped tables, a changed word) while
    still rejecting invented quotes."""
    if contains_verbatim(haystack, needle):
        return True
    import difflib

    q = normalize(needle).split()
    h = normalize(haystack).split()
    if len(q) < 4 or len(h) < len(q):
        return False
    first = set(q[:3]) | set(q[-3:])
    n = len(q)
    for i in range(0, len(h) - n + 1):
        window = h[i : i + n + 2]
        if not first & set(window):
            continue
        if difflib.SequenceMatcher(None, q, window, autojunk=False).ratio() >= threshold:
            return True
    return False
