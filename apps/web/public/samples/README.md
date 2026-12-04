# Synthetic sample pack

All files are fake. Use them only for testing. Do not upload real documents.

| File | What it tests | Expected result |
| --- | --- | --- |
| good-invoice.pdf | Native text PDF, exporter side (gross 1000, net 960) | Preview and text are readable. |
| good-packing-list.xlsx | Excel workbook, importer side (1000, 960, 40) | Cells are readable. All three checks pass. |
| mismatch-invoice.pdf | Native text PDF (gross 1040, net 960) | Same as good-invoice. |
| mismatch-packing-list.xlsx | Excel with wrong gross total (1030, 960, 40) | Gross weight and gross-vs-sum checks fail. |
| scanned-packing-list.pdf | Image-only PDF, no text layer (1000, 960, 40) | Page image shows. Text list is empty. |
| scanned-packing-list-mismatch.pdf | Image-only PDF (1030, 960, 40) | Page image shows. Gross checks fail. |
| photo-packing-list.jpg | JPEG scan or photo (1000, 960, 40) | Image preview only. |
| photo-packing-list.png | PNG scan or photo (1000, 960, 40) | Image preview only. |
| two-page-invoice.pdf | PDF with 2 pages (gross 1000, net 960) | Page 1 and page 2 can be opened. |
| french-invoice.pdf | French labels (Poids brut 1000, Poids net 960) | French labels are shown. |
| formula-packing-list.xlsx | Formula cell =SUM(B6:B7) | Formula value is unavailable. |
| encrypted-invoice.pdf | Password-protected PDF | The app refuses it and asks for an unlocked copy. |
| corrupt-invoice.pdf | Broken file | The app says the document cannot be read or is not supported. |
