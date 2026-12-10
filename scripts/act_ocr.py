"""Recover searchable page text from an official Act scan using local tools."""
import os
import re
import subprocess
import tempfile
from pathlib import Path


def _run(command, stage, env, timeout=120):
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                                env=env, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"{stage}: {command[0]} timed out after {timeout}s") from error
    except OSError as error:
        raise ValueError(f"{stage}: could not run {command[0]}: {error}") from error
    if result.returncode:
        message = result.stderr.decode("utf-8", errors="replace").strip()[-2048:]
        raise ValueError(f"{stage}: {command[0]} exited {result.returncode}: {message}")
    return result.stdout.decode("utf-8", errors="replace")


def extract_scan(pdf: Path, output: Path, languages: str, *, first_page=1, last_page=None) -> dict:
    """Recognize every page in order, then atomically publish UTF-8 text.

    Each physical page ends with one form feed, including pages without
    recognized alphanumeric characters. Their one-based indices are reported.
    A document with no recognized alphanumeric text raises ValueError.
    """
    pdf, output = Path(pdf).resolve(), Path(output)
    if pdf == output.resolve() or (output.exists() and pdf.samefile(output)):
        raise ValueError("OCR output must be separate from its source PDF")
    requested = languages.split("+")
    if not all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]*(?:/[A-Za-z0-9_][A-Za-z0-9_-]*)?", lang)
               for lang in requested):
        raise ValueError(f"Invalid Tesseract language selection: {languages!r}")
    env = {**os.environ, "LC_ALL": "C", "OMP_THREAD_LIMIT": "1"}
    version = _run(["tesseract", "--version"], "OCR engine", env, 15).splitlines()
    if not version or not version[0].strip():
        raise ValueError("Tesseract did not identify its version")
    installed = set(_run(["tesseract", "--list-langs"], "OCR languages", env, 15).splitlines())
    missing = [lang for lang in requested if lang not in installed]
    if missing:
        raise ValueError("Missing Tesseract language data: " + ", ".join(missing))
    info = _run(["pdfinfo", str(pdf)], "PDF metadata", env, 30)
    count = re.search(r"^Pages:\s*([0-9]+)\s*$", info, re.MULTILINE)
    if not count or not (pages := int(count.group(1))):
        raise ValueError("pdfinfo could not identify a positive page count")

    last = min(pages, last_page) if last_page is not None else pages
    if first_page < 1 or first_page > last:
        raise ValueError("OCR page range is outside the source PDF")
    output.parent.mkdir(parents=True, exist_ok=True)
    blank = []
    with tempfile.TemporaryDirectory(prefix=".act-ocr-", dir=output.parent) as temp:
        directory = Path(temp)
        staged = directory / "document.txt"
        prefix = directory / "page"
        image = prefix.with_suffix(".pgm")
        with staged.open("w", encoding="utf-8", newline="\n") as stream:
            for page in range(first_page, last + 1):
                stage = f"page {page}/{pages}"
                _run(["pdftoppm", "-f", str(page), "-l", str(page), "-singlefile",
                      "-gray", "-r", "300", "-scale-to", "3508", str(pdf), str(prefix)],
                     stage, env)
                if not image.is_file() or not image.stat().st_size:
                    raise ValueError(f"{stage}: pdftoppm produced no image")
                # The capped grayscale raster bounds recognition memory per page.
                text = _run(["tesseract", str(image), "stdout", "-l", languages],
                            stage, env).replace("\f", "\n").rstrip()
                image.unlink()
                if not any(char.isalnum() for char in text):
                    blank.append(page)
                stream.write(text + "\f")
        if len(blank) == last - first_page + 1 and last_page is None:
            raise ValueError(f"OCR recognized no alphanumeric text on any of {pages} pages")
        staged.replace(output)
    return {"pages": last-first_page+1, "source_pages": pages, "first_page": first_page, "engine": "tesseract", "version": version[0].strip(),
            "languages": languages, "blank_pages": blank}
