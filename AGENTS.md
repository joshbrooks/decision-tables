# Working on decision-tables

Run `just check` before each commit, and `just test-all` before a release.

- **Examples are invented.** This repository is public: use parcels and library loans, never a
  client's rules, forms or figures.
- **Tests go through the public names** and are called after the behaviour they protect. Break the
  line a new test protects, and see it fail, before you trust it.
- **`tests/wrong_uses.py`** holds mistakes the type checker must catch. Add one when you add a way to
  misuse something.
- **Documentation is tested.** Every Python block runs, page by page, and what it prints must be on
  the page. A changed promise about the checks belongs in `docs/what-is-checked.md` too.
- **No dependencies**, and Pyright and mypy strict without blanket ignores.
- **Plain names and words.** Use DMN's words where the glossary has them. A new public name goes in
  `__all__` and, if it is a word readers must learn, in the glossary.
