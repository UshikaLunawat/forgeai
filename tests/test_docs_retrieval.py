from pathlib import Path

from forgeai.docs import chunk_document, contains_verbatim, load_folder
from forgeai.retrieval import BM25Index, tokenize


def _make_folder(tmp_path: Path) -> Path:
    (tmp_path / "leave.md").write_text(
        "Annual leave\n\nShore staff receive 24 days of annual leave per calendar year.\n\n"
        "Unused leave of up to 5 days may be carried over to the next year.",
        encoding="utf-8",
    )
    (tmp_path / "parts.csv").write_text("part_no,name,price_usd\nP-100,Fuel filter,42.50\nP-200,Impeller,310\n", encoding="utf-8")
    (tmp_path / "image.png").write_bytes(b"\x89PNG")
    return tmp_path


def test_load_folder_reports_skipped(tmp_path):
    docs, skipped = load_folder(_make_folder(tmp_path))
    assert {d.id for d in docs} == {"leave.md", "parts.csv"}
    assert any("image.png" in s for s in skipped)
    csv_doc = next(d for d in docs if d.kind == "csv")
    assert csv_doc.columns == ["part_no", "name", "price_usd"]
    assert csv_doc.table[1]["name"] == "Impeller"


def test_chunking_overlap_and_ids(tmp_path):
    docs, _ = load_folder(_make_folder(tmp_path))
    leave = next(d for d in docs if d.id == "leave.md")
    chunks = chunk_document(leave, chunk_size=10, overlap=3)
    assert len(chunks) >= 2
    assert chunks[0].id == "leave.md#0"
    assert all(c.doc_id == "leave.md" for c in chunks)


def test_bm25_finds_right_doc(tmp_path):
    docs, _ = load_folder(_make_folder(tmp_path))
    chunks = [c for d in docs for c in chunk_document(d, 50, 10)]
    idx = BM25Index(chunks)
    hits = idx.search("how many days of annual leave do I get", top_k=2)
    assert hits[0][0].doc_id == "leave.md"
    hits = idx.search("price of the impeller", top_k=1)
    assert hits[0][0].doc_id == "parts.csv"
    assert idx.rank_of("impeller price", "parts.csv") == 1


def test_query_expansion_bridges_vocabulary(tmp_path):
    docs, _ = load_folder(_make_folder(tmp_path))
    chunks = [c for d in docs for c in chunk_document(d, 50, 10)]
    idx = BM25Index(chunks)
    assert idx.search("vacation entitlement", top_k=1) == []
    hits = idx.search("vacation entitlement", top_k=1, expansions={"vacation": ["annual leave"]})
    assert hits and hits[0][0].doc_id == "leave.md"


def test_verbatim_check_is_whitespace_and_quote_tolerant():
    assert contains_verbatim("Staff get 24  days\nof leave", "24 days of leave")
    assert contains_verbatim("the employee’s manager", "employee's manager")
    assert not contains_verbatim("Staff get 24 days", "25 days")


def test_tokenize_drops_stopwords_and_stems():
    assert tokenize("The filters are being replaced") == ["filter", "replac"]


def test_near_verbatim_tolerates_extraction_noise_but_not_inventions():
    from forgeai.docs import contains_near_verbatim

    text = "2.3 Claims | All expenses must be submitted within 30 calendar days of the travel completion date."
    assert contains_near_verbatim(text, "All expenses must be submitted within 30 calendar days of travel completion date")
    assert not contains_near_verbatim(text, "Employees get 40 days of paid sabbatical every single year")


def test_hyphen_variants_do_not_break_verbatim_quotes():
    # models often emit non-breaking hyphens (U+2011) where the PDF has a plain hyphen
    assert contains_verbatim("Travel during Dry-Dock: accommodation caps are reduced", "Travel during Dry-Dock: accommodation caps are reduced")
    assert contains_verbatim("Allowed class | <= 2 hours | Economy", "Allowed class | = 2 hours | Economy")
