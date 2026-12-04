# Synthetic verification pilot acceptance

The pilot was exercised against the real Next.js app, FastAPI, and a disposable local Supabase stack with Auth, PostgreSQL row-level security, and private Storage. Two synthetic reviewers were provisioned using Supabase invitation links. The browser checks used Chromium. A public host and external tester accounts still need to be provisioned.

## Corpus

The fixture creates 30 synthetic sea-import operations. It uses six document layout families, two of which are set aside for acceptance. It varies page and sheet placement, filenames, French and English labels, weight units, and JPEG or PNG mark evidence. Recorded scenarios include same-day or earlier draft transport dates, gross discrepancies, absent signature evidence, and missing inputs.

The browser journey and corpus replay use the same private API. Corpus evidence is linked with predetermined source coordinates and cells. Manual confirmations per operation estimate the number of reviewer interactions. Automated duration measures replay time. Human review time and supplier realism require a separate pilot with invited reviewers. These measurements apply to the synthetic MVP. The SRS has wider V1 release targets.

| Measure | Result |
| --- | ---: |
| Operations with seeded outcomes | 30 |
| Operations from the two held-out layout families | 10 |
| Documents processed | 150 |
| Confirmed source links retained in the runs | 258 of 258 |
| False passes across the five tracked findings per operation | 0 of 150 |
| Other outcome mismatches | 0 |
| Median source confirmations per operation | 9 |
| Median API replay duration per operation | 3.14 seconds |

## Reproduce

Apply the pilot setup and run its opt-in acceptance command with output capture disabled to see the corpus metrics. [Pilot setup](pilot-setup.md)

From `apps/api`, install `requirements-reconciliation.txt` alongside the API requirements and exercise the public rule-authoring interface over its separate stdio transport.

```bash
python -m pytest tests/test_public_rule_authoring.py -q
```

The transport test exercises discovery and the fixed fixture, rejects unsupported commands and resource lookups, and checks that private canaries stay out of tool responses and server logs.
