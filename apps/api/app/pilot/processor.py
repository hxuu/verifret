import base64
import json
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from fastapi import HTTPException

WORKER = Path(__file__).with_name("document_worker.py").resolve()
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
# Each isolated parse costs a process and bounded CPU. Cap concurrent work so a
# burst of uploads cannot exhaust the host before the per-request limits apply.
PROCESS_LIMIT = threading.BoundedSemaphore(2)
FILE_ERRORS = {
    "encrypted": (422, "The document is encrypted. Upload an unlocked copy."),
    "limits": (413, "The document exceeds the private processing limits."),
    "unreadable": (422, "The document could not be read. Upload a usable copy."),
    "unsupported": (415, "Use a PDF, XLSX, JPEG, or PNG document."),
}


def process(data: bytes, *command: str) -> bytes:
    sandbox = shutil.which("bwrap")
    if not sandbox:
        raise HTTPException(503, "Isolated document processing is unavailable")
    mounts = []
    roots = ["/usr", "/lib", "/lib64", "/etc/fonts", sys.base_prefix, sys.prefix]
    executable = Path(sys.executable)
    if executable.is_symlink():
        roots.append(str((executable.parent / executable.readlink()).parent.parent))
    for root in sorted({Path(name) for name in roots if Path(name).is_dir()}):
        if not any(root.is_relative_to(parent) for parent in mounts):
            mounts.append(root)
    args = [sandbox, "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
            "--tmpfs", "/tmp", "--dev", "/dev", "--chdir", "/tmp"]
    for mount in mounts:
        args.extend(("--ro-bind", str(mount), str(mount)))
    args.extend(("--ro-bind", str(WORKER), "/worker.py", "--", sys.executable, "-I", "/worker.py", *command))
    if not PROCESS_LIMIT.acquire(timeout=1):
        raise HTTPException(429, "Document processing is busy. Try again in a moment.")
    try:
        try:
            output = subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=12)
        except subprocess.TimeoutExpired:
            raise HTTPException(413, FILE_ERRORS["limits"][1]) from None
        except OSError:
            raise HTTPException(503, "Isolated document processing is unavailable") from None
    finally:
        PROCESS_LIMIT.release()
    if output.returncode == 1 and not output.stdout:
        raise HTTPException(503, "Isolated document processing is unavailable")
    if output.returncode != 0:
        raise HTTPException(422, FILE_ERRORS["unreadable"][1])
    return output.stdout


def inspect_document(data: bytes) -> dict:
    result = json.loads(process(data, "inspect"))
    if "error" in result:
        status, reason = FILE_ERRORS.get(result["error"], FILE_ERRORS["unreadable"])
        raise HTTPException(status, reason)
    return result


def preview_page(data: bytes, page: int) -> bytes:
    result = process(data, "raster", str(page))
    if not result.startswith(PNG_MAGIC):
        raise HTTPException(422, "A safe preview could not be created for this page")
    return result


def read_pdf_box(data: bytes, page: int, box: tuple[float, float, float, float]) -> str | None:
    result = json.loads(process(data, "read_box", str(page), *(str(coordinate) for coordinate in box)))
    if "reading" not in result:
        raise HTTPException(422, "The selected region could not be read.")
    return result["reading"]


def locate_text(data: bytes, page: int, quote: str) -> tuple[float, float, float, float] | None:
    """Find the on-page box for a quote a reviewer can see. Missing text stays unmapped."""
    encoded = base64.b64encode(quote[:512].encode("utf-8")).decode("ascii")
    result = json.loads(process(data, "locate", str(page), encoded))
    box = result.get("box")
    if not box:
        return None
    return tuple(float(value) for value in box)


def ocr_page(data: bytes, page: int) -> str:
    """Best-effort text for an image-only page. Empty when OCR is unavailable."""
    result = json.loads(process(data, "ocr", str(page)))
    return str(result.get("text") or "")[:12000]
