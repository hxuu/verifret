"""Small synthetic document fixtures for private intake."""

from pathlib import Path

import pymupdf


def native_invoice(directory: Path) -> Path:
    path = directory / "facture-export-synthetique.pdf"
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((72, 75), "FACTURE COMMERCIALE – SYNTHÉTIQUE", fontsize=18)
        page.insert_text((72, 130), "Poids brut : 1 080 kg")
        document.save(path)
    return path


def scanned_fixture(directory: Path) -> Path:
    path = directory / "synthetic-scan.pdf"
    with pymupdf.open() as source:
        page = source.new_page()
        page.insert_text((72, 75), "SYNTHETIC PACKING LIST", fontsize=18)
        page.insert_text((72, 130), "Company stamp")
        page.insert_text((72, 175), "Signer signature")
        scan = page.get_pixmap()
        with pymupdf.open() as scanned:
            scanned.new_page(width=page.rect.width, height=page.rect.height).insert_image(page.rect, pixmap=scan)
            scanned.save(path)
    return path
