# FAA citation format

Every study question should be verifiable against a current FAA publication
in under a minute. A citation is complete only with all of these fields:

| Field | Example | Notes |
|---|---|---|
| `book` | `PHAK` | One of `PHAK`, `AFH`, `AIM`, `AWH`, `ACS`, `14 CFR Part 61`, `14 CFR Part 91` |
| `edition` | `FAA-H-8083-25C` | Exact edition held, including addenda; page numbers are meaningless without it |
| `chapter` | `5` | Chapter number or title as printed; for 14 CFR use part/subpart |
| `section` | `Forces Acting on the Aircraft` | Section heading as printed |
| `page` | `5-2` | Printed page number, not PDF page number |
| `quote` | short proving quote | The sentence that proves the correct answer |

Rules enforced by `tools/validate_questions.py`:

- Cancelled publications are rejected. AC 00-6B and AC 00-45H were cancelled
  in 2022; weather questions cite the Aviation Weather Handbook
  (FAA-H-8083-28B, book code `AWH`).
- A citation present is not a citation verified. Verification is recorded
  separately (`verification.verifier/date/method`), and the verifier must
  not be the question's author.
- ACS mapping (`acs.area/task/element`) uses Private Pilot ACS codes
  (FAA-S-ACS-6C), e.g. area `PA.I`, task `PA.I.F`, element `PA.I.F.K1`.
  Element is required before a question can be marked `verified`.
- Status flow: `draft → screening → verified → live`. A flawed question is
  `quarantined` with a reason, never silently deleted.

FAA publications are U.S. government works. This format claims no FAA
affiliation or endorsement; it only makes sources checkable.
