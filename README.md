# Checkride Open Tools

Open tools for building **source-verified FAA Private Pilot study material**:
a question validator with automatic quality gates, an FAA citation schema,
and a video-slot data model for lesson apps.

Built by a licensed private pilot while developing a structured PPL learning
path. The commercial app and its question bank are not part of this repo;
the reusable tooling is, so other aviation educators can build on it.

> Not affiliated with or endorsed by the FAA. FAA publications are U.S.
> government works; this project only defines a citation format for them.

## Why

Student pilots are often handed answers they cannot verify. Every question
here must carry a complete, checkable citation to a current FAA book —
edition, chapter, section, printed page, and a short proving quote — and
pass automatic gates before a human ever sees it:

1. **Schema** — JSON Schema (`schema/question.schema.json`)
2. **Citation** — allowed current FAA books only; cancelled advisory
   circulars (AC 00-6B / AC 00-45H) are rejected, weather cites the
   Aviation Weather Handbook
3. **Answer-length bias** — fails when the correct answer is ≥1.5× longer
   than the longest distractor (students learn to "pick the longest")
4. **Duplicates** — token-similarity check inside the batch and against an
   existing bank you pass in
5. **One correct answer** — no duplicate/overlapping options, no
   "all/none of the above"
6. **Independent explanation** — no "the passage states…" references to
   text the student cannot see
7. **ACS consistency** — Private Pilot ACS area/task/element codes must agree
8. **Batch gates** — correct-answer position balance and longest-answer rate

## Quick start

No dependencies required (Python 3.9+). Optional: `pip install jsonschema`
for full JSON Schema enforcement.

```bash
git clone https://github.com/mendik770/checkride-open-tools.git
cd checkride-open-tools
python3 tools/validate_questions.py examples/sample-questions.json
python3 -m unittest discover -s tests -v
```

Check a new batch against your existing bank:

```bash
python3 tools/validate_questions.py my-batch.json --existing my-bank.json
```

Exit code is `1` if any question fails a gate, so it drops into CI as-is.

## What's inside

| Path | What |
|---|---|
| `tools/validate_questions.py` | The validator CLI (quality gates above) |
| `schema/question.schema.json` | Question + FAA citation + ACS schema |
| `examples/sample-questions.json` | 3 sample questions that pass the gates |
| `docs/citation-format.md` | The FAA citation format, field by field |
| `docs/video-slots.md` | Video-slot data model for lesson apps |
| `src/videoSlots.ts` | TypeScript types + validation for video slots |
| `tests/` | Tests for the validator gates |

## Sample question

```json
{
  "question": "In straight, level, unaccelerated flight, how do lift and weight compare?",
  "options": ["Lift equals weight", "Lift exceeds weight", "Weight exceeds lift"],
  "correct": 0,
  "source": { "book": "PHAK", "edition": "FAA-H-8083-25C", "chapter": 5,
              "section": "Forces Acting on the Aircraft", "page": "5-2",
              "quote": "…" },
  "acs": { "area": "PA.I", "task": "PA.I.F", "element": null }
}
```

See `examples/sample-questions.json` for complete records and
`docs/citation-format.md` for every field.

## Video slots

Lesson apps often ship before every lesson video exists. `docs/video-slots.md`
and `src/videoSlots.ts` define a slot model where each lesson has exactly one
slot — `ready` with a video/poster/captions, or `empty` and completable from
a chapter cover — and filling a slot later is a data change only, with no
progress reset for students.

## License

MIT — see [LICENSE](LICENSE). Contributions welcome, see
[CONTRIBUTING.md](CONTRIBUTING.md).
