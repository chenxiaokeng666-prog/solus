"""Read text out of attached documents. Stdlib only for Office formats
(they are zip files of XML); PDFs use pypdf when it is installed.
Phone-friendly: caps everywhere, no heavy deps.
"""

from __future__ import annotations

import re
import zipfile

MAX_CHARS = 20000

TEXT_EXTS = {".txt", ".md", ".csv", ".tsv", ".json", ".py", ".js", ".html",
             ".css", ".log", ".yaml", ".yml", ".toml", ".ini", ".sh", ".xml"}


def _xml_text(xml: str) -> str:
    """Pull visible text out of Office XML: paragraph/run boundaries become
    spaces/newlines, tags and entities are stripped."""
    xml = re.sub(r"</w:p>|</a:p>", "\n", xml)
    xml = re.sub(r"<[^>]+>", "", xml)
    for ent, ch in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"),
                    ("&quot;", '"'), ("&apos;", "'")):
        xml = xml.replace(ent, ch)
    return re.sub(r"\n{3,}", "\n\n", xml).strip()


def _zip_member_text(path: str, members) -> str:
    out = []
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist()
                 if any(re.fullmatch(m, n) for m in members)]
        for n in sorted(names):
            out.append(_xml_text(z.read(n).decode("utf-8", errors="replace")))
    return "\n".join(t for t in out if t)


def extract_text(path: str) -> str:
    """Best-effort text extraction, capped at MAX_CHARS."""
    lower = path.lower()
    ext = "." + lower.rsplit(".", 1)[-1] if "." in lower else ""
    try:
        if ext in TEXT_EXTS:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                return f.read(MAX_CHARS)
        if ext == ".docx":
            return _zip_member_text(path, [r"word/document\.xml"])[:MAX_CHARS]
        if ext == ".pptx":
            return _zip_member_text(path, [r"ppt/slides/slide\d+\.xml"])[:MAX_CHARS]
        if ext == ".xlsx":
            return _zip_member_text(
                path, [r"xl/sharedStrings\.xml",
                       r"xl/worksheets/sheet\d+\.xml"])[:MAX_CHARS]
        if ext == ".pdf":
            try:
                from pypdf import PdfReader
            except ImportError:
                return ("(PDF text extraction needs pypdf: "
                        "pip install pypdf)")
            reader = PdfReader(path)
            out = []
            for page in reader.pages[:30]:
                out.append(page.extract_text() or "")
                if sum(len(t) for t in out) > MAX_CHARS:
                    break
            return "\n".join(out)[:MAX_CHARS]
    except (zipfile.BadZipFile, KeyError, OSError) as e:
        return f"(could not read: {type(e).__name__})"
    return "(unsupported file type)"
