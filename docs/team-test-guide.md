# Verifret test guide (short version)

The full, printable guide is at:

**http://app.alpha.openscaler.net:9505/verifret-test-guide.html**

Use only synthetic documents. Never upload real invoices, names, or bank details.

## Login

Open **http://app.alpha.openscaler.net:9505/workspace**

| Person | Email | Password |
| --- | --- | --- |
| 1 | `tester1@verifret.test` | `Pilot2026!` |
| 2 | `tester2@verifret.test` | `Pilot2026!` |
| 3 | `tester3@verifret.test` | `Pilot2026!` |
| 4 | `tester4@verifret.test` | `Pilot2026!` |
| 5 | `tester5@verifret.test` | `Pilot2026!` |

Use one account per person.

## Sample files

All files are synthetic and served from the app:

- http://app.alpha.openscaler.net:9505/samples/README.md
- `good-invoice.pdf`, `good-packing-list.xlsx` — all weight checks pass
- `mismatch-invoice.pdf`, `mismatch-packing-list.xlsx` — wrong gross total, checks fail
- `scanned-packing-list.pdf` — image-only PDF, no text layer
- `photo-packing-list.jpg`, `photo-packing-list.png` — image uploads
- `two-page-invoice.pdf` — page navigation
- `french-invoice.pdf` — French labels
- `formula-packing-list.xlsx` — formula cell, value unavailable
- `encrypted-invoice.pdf` — must be refused
- `corrupt-invoice.pdf` — must be refused

## What to test and what to expect

1. **Sign in.** You should reach “Verification workspace”.
2. **Create an operation.** Give it a fake title and company. It appears in “Your operations”.
3. **Upload the good invoice.** Exporter / Commercial invoice. You should see the preview and the text “Gross shipment weight 1000 kg”.
4. **Add field evidence.** Drag over the number, choose Field evidence, Exporter, Gross weight, Confirmed, value 1000, unit kg, Save field. Repeat for net weight 960 kg.
   - Or click **Suggest fields**. The app shows grounded guesses with quotes. Click **Use**, check the quote, then save. On a scanned PDF the app uses OCR, but you still drag the box yourself.
5. **Upload the good packing list.** Importer / Packing list. Click cells B4, B5, B6 and save Gross weight 1000, Net weight 960, Packaging weight 40.
6. **Run verification.** You will see many cards; some are yellow “Needs input” because only the weight fields were filled. The three weight cards should be green:
   - Gross shipment weight — Pass
   - Net shipment weight — Pass
   - Gross weight versus net plus packaging — Pass
7. **Test the mismatch pack.** Repeat with the mismatch files. Gross shipment weight and Gross weight versus net plus packaging should be red Fail; net weight should be Pass. Record a reason on a red card.
8. **Test scanned PDF and photos.** Upload `scanned-packing-list.pdf`, `photo-packing-list.jpg`, `photo-packing-list.png`. The page image should show; the text list may be empty. You can still drag on the image and save fields.
9. **Test Excel and errors.** The formula workbook shows “Formula value unavailable”. The encrypted PDF shows “The document is encrypted. Upload an unlocked copy.” The corrupt file shows “Use a PDF, XLSX, JPEG, or PNG document.” (or a cannot-read message).
10. **Try the Test lab.** Open the **Test lab** tab and click **Run all checks**. Most checks should be green. The lab tries bad logins, broken files, huge files, a 31-page PDF, an encrypted PDF, and a report approval without MFA. It makes a small synthetic test shipment in your account.
11. **Choose a reader (optional).** Open the **AI reader** tab. The **Quick reader** works without a key. You can paste a Codex `auth.json` or point at an OpenAI-compatible base URL. Use test credentials only. Click **Test this reader**, then **Save reader**.
12. **Make the report.** Click Preview verification report, Set up MFA, scan the key in an authenticator app, enter the 6-digit code, Verify MFA, Approve report, Download approved PDF.

## What to send back

- Your name and login.
- Which tests worked and which did not.
- Any card that looked wrong.
- Whether scanned PDFs and photos worked.
- Whether Excel cells showed the right values.
- Whether the PDF downloaded.
- How long it took and which words were hard to understand.
- A screenshot if something broke. Do not send real documents.

## Limits

PDF, XLSX, JPG, PNG. Maximum 10 MB. Up to 30 PDF pages, 20 sheets, and 5,000 cells.
