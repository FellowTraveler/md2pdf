"""Post-processing helpers for pdf2md.

Kept in a dedicated module so pdf2md avoids external /bin/mv or /bin/rm calls
on TCC-protected folders (Downloads/Documents/Desktop) and so deduplication
and marker stripping are directly unit-testable.
"""
import os
import re
from pathlib import Path

PAGE_MARKER_RE = re.compile(r"(<!-- page-\d+ -->)")
PAGE_NUM_RE = re.compile(r"<!-- page-(\d+) -->")
PICTURE_COMMENT_RE = re.compile(r"<!-- (?:Start|End) of picture text -->\n?")
BR_TAG_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
WORD_RE = re.compile(r"[a-z0-9]+")
DEFAULT_CLEANUP_CHUNK_CHARS = 4000
MIN_CLEANUP_WORD_RATIO = 0.70


def strip_picture_text_markup(text):
    """Turn pymupdf4llm's picture-text HTML comments and <br> tags into plain text."""
    cleaned = PICTURE_COMMENT_RE.sub("", text)
    cleaned = BR_TAG_RE.sub("\n", cleaned)
    return re.sub(r"\n{3,}", "\n\n", cleaned)


def _split_long_text(text, max_chars):
    """Split text at blank-line boundaries so each piece stays near max_chars."""
    if len(text) <= max_chars:
        return [text]
    paragraphs = re.split(r"\n{2,}", text)
    chunks, current = [], []
    current_len = 0
    for para in paragraphs:
        added = len(para) + (2 if current else 0)
        if current and current_len + added > max_chars:
            chunks.append("\n\n".join(current))
            current = [para]
            current_len = len(para)
        else:
            current.append(para)
            current_len += added
    if current:
        chunks.append("\n\n".join(current))
    return chunks


def split_cleanup_chunks(raw_md, max_chars=DEFAULT_CLEANUP_CHUNK_CHARS):
    """Split page-marked markdown into (page_marker, body) chunks sized for reliable LLM cleanup."""
    segments = PAGE_MARKER_RE.split(raw_md)
    chunks = []
    pending_marker = ""
    for seg in segments:
        if PAGE_NUM_RE.fullmatch(seg):
            pending_marker = seg
            continue
        body = strip_picture_text_markup(seg).strip()
        if not body:
            continue
        for idx, piece in enumerate(_split_long_text(body, max_chars)):
            chunks.append((pending_marker if idx == 0 else "", piece))
        pending_marker = ""
    return chunks


def accept_cleaned_chunk(raw_chunk, cleaned_chunk, min_word_ratio=MIN_CLEANUP_WORD_RATIO):
    """Return cleaned_chunk unless it is empty or dropped too many words from raw_chunk."""
    if not cleaned_chunk or not cleaned_chunk.strip():
        return raw_chunk
    raw_words = len(WORD_RE.findall(raw_chunk))
    cleaned_words = len(WORD_RE.findall(cleaned_chunk))
    if raw_words >= 20 and cleaned_words < raw_words * min_word_ratio:
        return raw_chunk
    return cleaned_chunk.strip()


def atomic_write_text(path, content):
    """Write UTF-8 text atomically using Python's os.replace (same TCC identity)."""
    target = Path(path)
    tmp = target.with_name(f"{target.name}.tmp.{os.getpid()}")
    try:
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, target)
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def strip_page_markers(content):
    """Remove all <!-- page-N --> comments and tidy surrounding blank lines."""
    cleaned = re.sub(r"<!-- page-\d+ -->\n?", "", content)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.lstrip("\n")


def _word_bigrams(text):
    words = WORD_RE.findall(text.lower())
    if len(words) < 2:
        return set(words)
    return set(zip(words, words[1:]))


def is_duplicate_text(candidate, existing_doc, threshold=0.45):
    """Return True if candidate markdown mostly repeats text already in existing_doc."""
    cand_bigrams = _word_bigrams(candidate)
    if len(cand_bigrams) < 6:
        return False
    doc_bigrams = _word_bigrams(existing_doc)
    if not doc_bigrams:
        return False
    overlap = len(cand_bigrams & doc_bigrams) / len(cand_bigrams)
    return overlap >= threshold


def insert_page_images(content, page_images):
    """Insert extracted image markdown after each page's content and strip page markers."""
    if not page_images:
        return strip_page_markers(content)

    remaining = {k: list(v) for k, v in page_images.items()}
    segments = PAGE_MARKER_RE.split(content)
    result_parts = []
    current_page = None

    for seg in segments:
        m = PAGE_NUM_RE.match(seg)
        if m:
            current_page = int(m.group(1))
        else:
            result_parts.append(seg)
            if current_page is not None and current_page in remaining:
                for img_md in remaining.pop(current_page):
                    result_parts.append(f"\n\n{img_md}\n\n")

    for pnum in sorted(remaining.keys()):
        for img_md in remaining[pnum]:
            result_parts.append(f"\n\n{img_md}\n\n")

    return strip_page_markers("".join(result_parts))
