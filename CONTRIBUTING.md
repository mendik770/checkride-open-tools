# Contributing

Thanks for helping aviation students learn from verifiable sources.

- Questions and examples must cite a current FAA publication (book, edition,
  chapter/section, printed page, short proving quote). No proprietary
  question banks, no copied explanations from commercial prep products.
- Keep distractors at the same level of detail as the correct answer; the
  validator's length-bias gate will flag "pick the longest" cues.
- Run `python3 -m unittest discover -s tests -v` and
  `python3 tools/validate_questions.py examples/sample-questions.json`
  before opening a pull request.
- Small, focused pull requests with a clear description are easiest to review.
