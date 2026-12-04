# Automatic review of an import procedure

One click on **Run automatic review** in a shipment file runs, in this order, for every current
document of the procedure (`POST /api/pilot/operations/{id}/auto-review`):

| Step | What happens | Code |
|---|---|---|
| censor | Workspace sensitive terms become `[REDACTED]` in the text before it leaves the API | `redactions.py` |
| read | The AI reader proposes facts from the censored text only | `llm.py` |
| ground | A proposal survives only if its own quote states it: same number next to the same unit or currency, same calendar date, same cell value. Nothing is repaired | `llm._ground`, `evidence_text.py` |
| guard | A grounded value or quote that matches a sensitive term is withheld | `llm.suggest_fields` |
| record | Surviving facts are saved as observations made by the model. A person's own observation of the same field always wins | `auto_review.py` |
| check | All documents of the procedure are compared with each other | `consistency.py` |
| ask | Every failing rule asks a person to validate it | `POST …/runs/{run}/validations` |

## Validation

A failing procedure rule names the documents that disagree (`details.suspects`) and asks:

- **The document is wrong** – recorded on the run; the finding stays open in the report.
- **The AI misread it** – the model's readings of the suspect document are excluded and the same
  reading is never recorded again. Run the review again to re-check.

Stamps and signatures cannot be proven from text, so the reader never proposes them; final invoices
and packing lists still need a person to mark them on the page.

## Rules

Weights are converted to kg (g, kg, t/mt/tonnes, lb/lbs) and compared with a 0.5 % tolerance.
Amounts are compared to the cent and only within one currency; currencies are never converted.

| Rule | Meaning |
|---|---|
| `procedure.agree.<field>` | Every document stating gross, net or packaging weight, declared amount, domiciliation, on-board or transport issue date agrees. The majority wins; the others are suspects |
| `procedure.currency` | Amounts of one procedure use one currency |
| `procedure.internal.<field>` | One document states two different values for the same total |
| `procedure.arithmetic.balance` / `gross_below_net` | Inside a document: gross = net + packaging, and net ≤ gross |
| `procedure.lines.weight` / `lines.amount` | Item weights add up to gross or net; line amounts add up to the declared amount |
| `procedure.balance` | Across documents: consensus gross = consensus net + packaging |
| `procedure.date_order` | Domiciliation precedes the on-board and transport issue dates (blocking) |
| `procedure.coverage` | Nothing to compare yet |

Values that depend on other values are derived inside one document before comparison and marked
`derived`: gross = net + packaging (and each of the three from the other two), declared amount =
sum of line amounts.

## Sensitive terms

Matching ignores case, accents, full-width forms, Cyrillic and Greek look-alike letters, invisible
characters (zero-width, soft hyphen), up to three separators between letters (`A.t.l.a.s`,
`A t l a s`) and common digit swaps (`4tl4s`). A term that carries a number of six digits or more also
hides that number on its own. Document text cannot close the `<document>` block of the prompt.

Not covered: translations, transliterations into another script (Arabic), encodings (base64), and
partial forms the owner did not list (add "Atlas" as well as "Atlas Équipement").

`tests/test_auto_review.py` replays a hostile document and a hostile model: the prompt never holds
a term in any disguise, and no response, stored observation or run contains one.
