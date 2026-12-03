import pytest

from app.services.pdf_ingest import chunk_pages, clean_pdf_text


def test_clean_pdf_text_strips_boxes_and_fixes_ligatures():
    raw = "e\ufb00ect of \ufb01lter \ufffd\ue001   x"
    assert clean_pdf_text(raw) == "effect of filter x"


def test_clean_pdf_text_normalizes_math_unicode_and_cmap():
    raw = "\U0001d458\u0be6 \U0001d465\u0b35 \U0001d466\u11f1 = \u0d6b\U0001d461 + 1\u0d6f \u2044 6\n\U0001d452.8\u0beb"
    assert clean_pdf_text(raw) == "k_s x_1 y' = (t + 1) / 6\ne.8x"


def test_chunk_pages_single_page_with_overlap():
    words = [f"w{i}" for i in range(12)]
    chunks = chunk_pages([(1, " ".join(words))], chunk_size=5, overlap=2)

    assert len(chunks) == 4
    assert chunks[0].page == 1
    assert chunks[0].chunk_index == 0
    assert chunks[0].text == "w0 w1 w2 w3 w4"
    # step = 5 - 2 = 3 -> starts at index 3
    assert chunks[1].text == "w3 w4 w5 w6 w7"
    # starts at index 6
    assert chunks[2].text == "w6 w7 w8 w9 w10"
    # starts at index 9 -> remaining tail
    assert chunks[3].text == "w9 w10 w11"


def test_chunk_pages_preserves_page_numbers():
    pages = [(1, "alpha beta"), (3, "gamma delta epsilon")]
    chunks = chunk_pages(pages, chunk_size=10, overlap=2)

    assert [(c.page, c.chunk_index, c.text) for c in chunks] == [
        (1, 0, "alpha beta"),
        (3, 0, "gamma delta epsilon"),
    ]


def test_chunk_pages_validates_bounds():
    with pytest.raises(ValueError):
        chunk_pages([(1, "hello")], chunk_size=0, overlap=0)
    with pytest.raises(ValueError):
        chunk_pages([(1, "hello")], chunk_size=5, overlap=5)
    with pytest.raises(ValueError):
        chunk_pages([(1, "hello")], chunk_size=5, overlap=-1)
