#!/usr/bin/env python3
"""שערי איכות אוטומטיים לשאלות Checkride Mastery.

בודק קובץ שאלות (פורמט חדש לפי schema/question.schema.json, או פורמט legacy
של המאגר הקיים) ומדווח PASS/FAIL עם סיבות. exit code 1 אם יש FAIL אחד לפחות.

שערים לכל שאלה:
  1. סכמה (JSON Schema אם מותקן jsonschema; אחרת בדיקת שדות בסיסית)
  2. ציטוט קיים ומלא: ספר FAA מותר + מהדורה + פרק + סעיף + עמוד + ציטוט מילולי
  3. הטיית אורך: FAIL אם התשובה הנכונה ארוכה פי >=1.5 מהמסיח הארוך ביותר;
     WARN אם היא הארוכה ביותר ביחס >1.25 (רמז אורך)
  4. כפילות: דמיון טוקנים (Jaccard בלי מילות עצירה) מול המאגר הקיים ובתוך
     האצווה — FAIL >= 0.70, WARN >= 0.55
  5. תשובה אחת נכונה: אין אפשרויות כפולות/חופפות מהותית
  6. אין "all/none of the above"
  7. הסבר עצמאי: לא "The passage states..." ולא הפניה לטקסט שלא קיים במסך
  8. עקביות ACS (area/task/element), visual בלי נכס, verification ל-verified/live

שערי אצווה (n>=20):
  9. איזון מיקום תשובה נכונה: FAIL אם אינדקס אחד >45% מהאצווה
 10. שיעור "הנכונה היא הארוכה ביותר": FAIL אם >42% (יעד 33%-42%)

שימוש:
  validate_questions.py BATCH.json [--existing BANK.json] [--quarantine Q.json]
                        [--live-only] [--json OUT.json] [--warn-as-fail]
                        [--max-length-ratio 1.5] [--dup-fail 0.70] [--dup-warn 0.55]
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_SCHEMA = HERE.parent / "schema" / "question.schema.json"
DEFAULT_BANK = None  # pass --existing BANK.json to check duplicates against your bank
DEFAULT_QUARANTINE = None  # pass --quarantine Q.json if you keep a quarantine list

ALLOWED_BOOKS = {"PHAK", "AFH", "AIM", "AWH", "ACS", "14 CFR Part 61", "14 CFR Part 91"}
CANCELLED = ("00-6B", "00-45H", "AC 00-6", "AC 00-45")  # בוטלו 22.12.2022; מזג אוויר = AWH 28B
STOP = set(
    "the a an of to in is are was were what which when during for and or with at on by from as it its "
    "you your pilot aircraft airplane flight following".split()
)
BAD_EXPLANATION = [
    "passage states", "text states", "according to the passage", "according to the text",
    "provided text", "the excerpt", "as stated in the passage", "the passage says",
]
ALL_OF_ABOVE = ["all of the above", "none of the above", "both a and b", "both b and c", "both a and c"]


def tokens(text):
    return set(re.findall(r"[a-z0-9]+", (text or "").lower())) - STOP


def jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def load_items(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("questions"), list):
        return data["questions"]
    raise ValueError(f"{path}: expected a JSON list or {{'questions': [...]}}")


def is_legacy(q):
    return "source" not in q and "citation" in q


# ---------- שער 1: סכמה ----------
def schema_errors(q, schema):
    if is_legacy(q):
        return ["legacy format: missing source{book,edition,chapter,section,page,quote}, "
                "acs{}, lesson{}, difficulty, status — not conforming to question.schema.json"]
    try:
        import jsonschema
    except ImportError:
        errs = []
        for f in schema.get("required", []):
            if f not in q:
                errs.append(f"missing required field '{f}'")
        return errs
    # FormatChecker: בלי זה format:uuid/date בסכמה לא נאכף (ממצא בורד 18.12.2026)
    v = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
    return [f"{'.'.join(str(p) for p in e.absolute_path) or '(root)'}: {e.message}"
            for e in sorted(v.iter_errors(q), key=lambda e: list(e.absolute_path))]


# ---------- שער 2: ציטוט ----------
def citation_issues(q):
    """מחזיר (fails, warns)."""
    fails, warns = [], []
    if is_legacy(q):
        cit = (q.get("citation") or "").strip()
        if not cit:
            return ["citation missing"], warns
        parts = [p.strip() for p in cit.split("·")]
        if len(parts) == 2 and parts[0].lower() == parts[1].lower():
            warns.append(f"citation duplicated 'X · X': {cit!r}")
        if any(c in cit for c in CANCELLED):
            fails.append(f"citation to cancelled AC (weather must cite AWH 28B): {cit!r}")
        if "25B" in cit:
            warns.append("cites PHAK 25B; held edition is 25C + MOSAIC addendum — page/quote must be re-checked")
        if not re.search(r"(PHAK|AFH|AIM|AWH|ACS|CFR|FAR|Pilot|Handbook|Manual|Aviation Weather)", cit, re.I):
            fails.append(f"no identifiable FAA book in citation: {cit!r}")
        if not re.search(r"(ch\.?|chapter|§|91\.|61\.|part|p\.|page|\d+-\d+-\d+)", cit, re.I):
            fails.append(f"citation has no chapter/section/page locator: {cit!r}")
        elif re.fullmatch(r".*p\.\s*\d+\s*", cit, re.I) and not re.search(r"ch|chapter|§", cit, re.I):
            warns.append(f"page-only citation, no chapter/section/edition: {cit!r}")
        warns.append("legacy citation: no edition, no verbatim quote — cannot be verified as-is")
        return fails, warns
    src = q.get("source") or {}
    book = src.get("book", "")
    if book not in ALLOWED_BOOKS:
        fails.append(f"source.book {book!r} not in allowed FAA books {sorted(ALLOWED_BOOKS)}")
    for f in ("edition", "chapter", "section", "page", "quote"):
        if src.get(f) in (None, "", []):
            fails.append(f"source.{f} missing — citation incomplete")
    quote = (src.get("quote") or "").strip()
    if quote and len(quote) < 40:
        fails.append(f"source.quote too short ({len(quote)} chars < 40) to prove the answer")
    if any(c in str(src.get("edition", "")) for c in CANCELLED):
        fails.append("edition cites cancelled AC 00-6B/00-45H")
    return fails, warns


# ---------- שערים 3,5,6,7,8 ----------
def content_issues(q, max_ratio):
    fails, warns = [], []
    opts = q.get("options") or []
    correct = q.get("correct")
    if len(opts) != 3:
        fails.append(f"options: expected exactly 3, got {len(opts)}")
        return fails, warns
    if not isinstance(correct, int) or not (0 <= correct < 3):
        fails.append(f"correct index invalid: {correct!r}")
        return fails, warns

    # 3. הטיית אורך
    clen = len(opts[correct].strip())
    dlen = max(len(o.strip()) for i, o in enumerate(opts) if i != correct) or 1
    ratio = clen / dlen
    if ratio >= max_ratio:
        fails.append(f"length bias: correct answer {ratio:.2f}x longest distractor (> {max_ratio}) — "
                     "rewrite distractors at equal detail, do not shorten the correct answer into inaccuracy")
    elif clen > dlen and ratio > 1.25:
        warns.append(f"length cue: correct is longest at {ratio:.2f}x longest distractor")
    elif ratio < 0.5:
        warns.append(f"reverse length cue: correct is only {ratio:.2f}x longest distractor")

    # 5. אפשרויות כפולות / חופפות (חשד לשתי תשובות נכונות)
    norm = [re.sub(r"\s+", " ", o.strip().lower()) for o in opts]
    if len(set(norm)) < 3:
        fails.append("duplicate options within the question")
    toks = [tokens(o) for o in opts]
    for i in range(3):
        for j in range(i + 1, 3):
            # מסיחים מקבילים לגיטימיים חופפים בטוקנים (אותו משפט, מספר/סדר שונה) —
            # לכן חפיפה היא WARN לבדיקה אנושית; FAIL רק על כפילות מדויקת למעלה.
            if toks[i] and toks[j] and jaccard(toks[i], toks[j]) >= 0.85 and norm[i] != norm[j]:
                warns.append(f"options {i} and {j} overlap heavily (Jaccard {jaccard(toks[i], toks[j]):.2f}) — "
                             "human check: parallel distractors or two correct answers?")

    # 6. all of the above
    for i, o in enumerate(opts):
        if any(p in o.lower() for p in ALL_OF_ABOVE):
            fails.append(f"option {i} uses 'all/none of the above' style: {o!r}")

    # 7. הסבר עצמאי
    expl = (q.get("explanation") or "").strip()
    if not expl:
        fails.append("explanation missing")
    else:
        low = expl.lower()
        for p in BAD_EXPLANATION:
            if p in low:
                fails.append(f"explanation is not standalone ({p!r}...) — teach, don't point at a passage")
                break
        if len(expl) < 40:
            fails.append(f"explanation too short ({len(expl)} chars)")
        elif len(expl) < 80:
            warns.append(f"explanation short ({len(expl)} chars < 80)")

    # 8. עקביות ACS / visual / verification / status
    if is_legacy(q):
        area, task = q.get("area", ""), q.get("task", "")
        if area and task and not task.startswith(area + "."):
            fails.append(f"ACS mismatch: task {task} not under area {area}")
        if q.get("visual"):
            fails.append("visual=true but legacy bank has no image asset field")
    else:
        acs = q.get("acs") or {}
        area, task, element = acs.get("area", ""), acs.get("task", ""), acs.get("element")
        if area and task and not task.startswith(area + "."):
            fails.append(f"ACS mismatch: task {task} not under area {area}")
        if element and task and not element.startswith(task + "."):
            fails.append(f"ACS mismatch: element {element} not under task {task}")
        # משימת ACS חייבת להתקיים ב-FAA-S-ACS-6C (אין PA.IV.M=go-around, אין PA.XI.B)
        VALID_TASKS = {
            "PA.I.A","PA.I.B","PA.I.C","PA.I.D","PA.I.E","PA.I.F","PA.I.G","PA.I.H",
            "PA.II.A","PA.II.B","PA.II.C","PA.II.D","PA.II.F",
            "PA.III.A","PA.III.B",
            "PA.IV.A","PA.IV.B","PA.IV.C","PA.IV.D","PA.IV.E","PA.IV.F","PA.IV.M","PA.IV.N",
            "PA.V.A","PA.V.B","PA.VI.A","PA.VI.B","PA.VI.C","PA.VI.D",
            "PA.VII.A","PA.VII.B","PA.VIII.A","PA.VIII.B","PA.VIII.C","PA.VIII.D","PA.VIII.E","PA.VIII.F",
            "PA.IX.A","PA.IX.B","PA.IX.C","PA.IX.D","PA.X.A","PA.XI.A","PA.XII.A"}
        if task and task not in VALID_TASKS:
            fails.append(f"ACS task {task} does not exist in FAA-S-ACS-6C")
        # שיעור חייב לשבת בפרק שלו במסלול 72
        CHAPTER_RANGES = {1:(1,10),2:(11,20),3:(21,28),4:(29,37),5:(38,45),6:(46,53),7:(54,60),8:(61,68),9:(69,72)}
        lesson = q.get("lesson") or {}
        ch, ln = lesson.get("chapter"), lesson.get("lesson_number")
        if isinstance(ch,int) and isinstance(ln,int):
            lo_hi = CHAPTER_RANGES.get(ch)
            if not lo_hi or not (lo_hi[0] <= ln <= lo_hi[1]):
                fails.append(f"lesson {ln} is not in chapter {ch} of the 72-lesson path")
        status = q.get("status")
        if status in ("verified", "live"):
            if not q.get("verification"):
                fails.append(f"status={status} without verification record")
            if not element:
                fails.append(f"status={status} without ACS element code")
            verifier = (q.get("verification") or {}).get("verifier","")
            if q.get("author") and verifier.strip().lower() == q["author"].strip().lower():
                fails.append("verifier == author — verification must be independent")
        if status == "quarantined" and not q.get("quarantine_reason"):
            fails.append("status=quarantined without quarantine_reason")
        if q.get("visual") and not q.get("asset"):
            fails.append("visual=true without asset")
    return fails, warns


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("batch", help="JSON file with questions to validate")
    ap.add_argument("--existing", default=None,
                    help="existing bank JSON for duplication check")
    ap.add_argument("--quarantine", default=None)
    ap.add_argument("--live-only", action="store_true",
                    help="exclude quarantined ids from the batch before validating")
    ap.add_argument("--schema", default=str(DEFAULT_SCHEMA))
    ap.add_argument("--max-length-ratio", type=float, default=1.5)
    ap.add_argument("--dup-fail", type=float, default=0.70)
    ap.add_argument("--dup-warn", type=float, default=0.55)
    ap.add_argument("--json", dest="json_out", help="also write full report JSON to this path")
    ap.add_argument("--warn-as-fail", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="summary only, no per-question lines")
    args = ap.parse_args(argv)

    schema = json.loads(Path(args.schema).read_text(encoding="utf-8"))
    items = load_items(args.batch)

    quarantined = set()
    if args.quarantine and Path(args.quarantine).exists():
        quarantined = set(json.loads(Path(args.quarantine).read_text(encoding="utf-8")).get("ids", []))
    if args.live_only and quarantined:
        before = len(items)
        items = [q for q in items if q.get("id") not in quarantined]
        print(f"live-only: excluded {before - len(items)} quarantined, validating {len(items)}")

    existing = []
    if args.existing and Path(args.existing).exists() and Path(args.existing).resolve() != Path(args.batch).resolve():
        existing = load_items(args.existing)
    elif args.existing and Path(args.existing).exists():
        print("note: batch == existing bank; duplication checked internally only")
    existing_toks = [(e.get("id"), tokens(e.get("question", ""))) for e in existing]

    results = []
    batch_toks = [tokens(q.get("question", "")) for q in items]
    gate_fail = Counter()
    for idx, q in enumerate(items):
        fails, warns = [], []

        for e in schema_errors(q, schema):
            fails.append(f"[schema] {e}")
            gate_fail["schema"] += 1
        cf, cw = citation_issues(q)
        fails += [f"[citation] {x}" for x in cf]
        warns += [f"[citation] {x}" for x in cw]
        if cf:
            gate_fail["citation"] += 1
        kf, kw = content_issues(q, args.max_length_ratio)
        for x in kf:
            tag = ("length" if x.startswith(("length", "reverse")) else
                   "options" if "option" in x else
                   "explanation" if x.startswith("explanation") else "consistency")
            gate_fail[tag] += 1
            fails.append(f"[{tag}] {x}")
        warns += [f"[content] {x}" for x in kw]

        # 4. כפילות — פנימית ומול המאגר (בלי השוואה לעצמה לפי id)
        best, best_ref = 0.0, None
        for j, other in enumerate(items):
            if j == idx or other.get("id") == q.get("id"):
                continue
            s = jaccard(batch_toks[idx], batch_toks[j])
            if s > best:
                best, best_ref = s, f"batch:{other.get('id')}"
        for eid, etoks in existing_toks:
            if eid == q.get("id"):
                continue
            s = jaccard(batch_toks[idx], etoks)
            if s > best:
                best, best_ref = s, f"bank:{eid}"
        if best >= args.dup_fail:
            fails.append(f"[duplicate] token similarity {best:.2f} with {best_ref} (>= {args.dup_fail})")
            gate_fail["duplicate"] += 1
        elif best >= args.dup_warn:
            warns.append(f"[duplicate] token similarity {best:.2f} with {best_ref} — human check: same concept, different angle?")

        results.append({"id": q.get("id"), "question": (q.get("question") or "")[:100],
                        "status": "FAIL" if fails else "PASS", "fails": fails, "warns": warns})

    # שערי אצווה — בלי שאלות בהסגר (הן לא יוצגו; ממצא בורד 18.12.2026)
    batch_fails, batch_warns = [], []
    gate_items = [q for q in items if q.get("status") != "quarantined"]
    n = len(gate_items)
    if n:
        pos = Counter(q.get("correct") for q in gate_items if isinstance(q.get("correct"), int))
        longest = sum(
            1 for q in gate_items
            if len(q.get("options") or []) == 3 and isinstance(q.get("correct"), int)
            and len(q["options"][q["correct"]].strip()) >
            max(len(o.strip()) for i, o in enumerate(q["options"]) if i != q["correct"])
        )
        # תוחלת הצלחה של אסטרטגיית "בחר את הארוכה" (שוויון = בחירה אקראית בין הארוכות).
        # המדד הקפדני לבדו מסתיר רמז-שוויון: batch-001 קפדני 26.7% אבל תוחלת 40.6%.
        pick_longest = 0.0
        for q in gate_items:
            if len(q.get("options") or []) == 3 and isinstance(q.get("correct"), int):
                lens = [len(o.strip()) for o in q["options"]]
                if lens[q["correct"]] == max(lens):
                    pick_longest += 1 / lens.count(max(lens))
        pos_share = {k: round(v / n, 3) for k, v in sorted(pos.items())}
        longest_share = longest / n
        print(f"\nbatch gates: n={n} (excl. quarantined)  correct-position share={pos_share}  "
              f"correct-is-longest(strict)={longest}/{n} ({longest_share:.1%}, target 33%-42%)  "
              f"pick-longest expected={pick_longest/n:.1%} (chance 33.3%)")
        if n >= 20:
            if pos and max(pos.values()) / n > 0.45:
                batch_fails.append(f"[batch-position] one index holds {max(pos.values())/n:.1%} of correct answers (>45%) — rebalance")
            elif pos and max(pos.values()) / n > 0.40:
                batch_warns.append(f"[batch-position] max index share {max(pos.values())/n:.1%} (>40%)")
            if longest_share > 0.42:
                batch_fails.append(f"[batch-length] correct is longest (strict) in {longest_share:.1%} (>42%) — length cue at batch level")
            if pick_longest / n > 0.45:
                batch_fails.append(f"[batch-length] pick-longest strategy succeeds {pick_longest/n:.1%} (>45%) — length/tie cue at batch level")
            elif pick_longest / n > 0.42:
                batch_warns.append(f"[batch-length] pick-longest strategy succeeds {pick_longest/n:.1%} (>42%)")
        else:
            batch_warns.append("batch too small (<20) for position/length batch gates — checked per-question only")
    for x in batch_fails:
        print("FAIL", x)
    for x in batch_warns:
        print("WARN", x)

    passed = sum(1 for r in results if r["status"] == "PASS")
    warned = sum(1 for r in results if r["warns"])
    total = len(results)
    n_quar = sum(1 for q in items if q.get("status") == "quarantined")
    print(f"\n=== {passed} PASS / {total - passed} FAIL  (of {total}; {warned} with warnings; "
          f"{n_quar} quarantined, not usable) ===")
    content_pass = sum(1 for r in results
                       if not [f for f in r["fails"] if not f.startswith("[schema]")])
    if content_pass != passed:
        print(f"    (excluding the schema-migration gate alone: {content_pass} PASS / {total - content_pass} FAIL)")
    if gate_fail:
        print("failures by gate (questions):", dict(gate_fail.most_common()))
    if not args.quiet:
        for r in results:
            if r["status"] == "FAIL" or r["warns"]:
                print(f"\n{r['status']} {r['id']}  {r['question']}")
                for f in r["fails"]:
                    print("   FAIL", f)
                for w in r["warns"]:
                    print("   WARN", w)

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(
            {"batch": args.batch, "n": total, "pass": passed, "fail": total - passed,
             "gate_failures": dict(gate_fail), "batch_fails": batch_fails,
             "batch_warns": batch_warns, "results": results},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\nreport written: {args.json_out}")

    bad = (total - passed) > 0 or bool(batch_fails) or (args.warn_as_fail and (warned or batch_warns))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
