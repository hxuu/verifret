"""Known format and processing failures exercised on the signed-in upload surface."""
from pathlib import Path

import pymupdf


def invalid_uploads(directory: Path):
    unsupported = directory / "synthetic.txt"
    unsupported.write_text("synthetic text file")
    broken = directory / "corrupt.pdf"
    broken.write_bytes(b"%PDF-1.4\nmalformed")
    oversized = directory / "oversized.pdf"
    with oversized.open("wb") as file:
        file.truncate(10 * 1024 * 1024 + 1)
    encrypted = directory / "encrypted.pdf"
    with pymupdf.open() as document:
        document.new_page()
        document.save(encrypted, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="synthetic")
    return (
        (unsupported, 415, "Use a PDF, XLSX, JPEG, or PNG document."),
        (broken, 422, "The document could not be read. Upload a usable copy."),
        (oversized, 413, "The upload exceeds the 10 MiB limit."),
        (encrypted, 422, "The document is encrypted. Upload an unlocked copy."),
    )
