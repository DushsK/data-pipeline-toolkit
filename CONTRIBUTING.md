# Contributing to Data Pipeline Toolkit

Thanks for your interest. This is a small personal project (started
December 2026) by Vivek Bhamboo, so contributions are welcome but
review may take a little while. Bug reports, small fixes, tests, and
documentation improvements are all genuinely useful.

## Ground rules

- **Standard library only.** The toolkit intentionally has no runtime
  dependencies and targets Python 3.10+. Please don't add a dependency
  without discussing it in an issue first. (An optional pandas adapter
  is on the roadmap, but it must stay optional.)
- **No employer code or data.** Everything here is original. Please
  only contribute code and sample data you have the right to share.
- **Keep it honest and simple.** Prefer a small, readable change over
  a clever one.

## Getting started

```bash
git clone https://github.com/Vivekbhamboo7/data-pipeline-toolkit.git
cd data-pipeline-toolkit
```

There is nothing to install — the package uses only the Python
standard library.

## Running the tests

```bash
python3 -m unittest discover -s tests -v
# or, if you have pytest installed:
python3 -m pytest tests/
```

All tests should pass before and after your change. If you add or
change behaviour, add or update a test for it in `tests/`.

## Running the demo

```bash
python3 examples/demo_pipeline.py
```

This cleans the sample orders file, validates it, runs quality
checks (including a referential check against the sample customers),
and writes `examples/output/orders_clean.csv`. It's a good smoke test
that your change didn't break the end-to-end flow.

You can also try the CLI:

```bash
python3 -m data_pipeline_toolkit profile sample_data/orders.csv
python3 -m data_pipeline_toolkit value-counts sample_data/orders.csv status
```

## Style

- Follow the existing code style: type hints on public functions,
  docstrings explaining *why*, and small single-purpose modules.
- Values in generated SQL must always be bind parameters, never
  string-interpolated. Identifiers go through the existing quoting /
  validation helpers.
- Error handling should collect and report problems (like schema
  validation does) rather than failing silently.

## Making a change

1. Open an issue first for anything larger than a small fix, so we
   can agree on the approach. Issues labelled `good first issue` are
   a good place to start.
2. Fork the repo and create a branch, e.g. `fix/dedupe-keep-last`
   or `feature/config-driven-pipeline`.
3. Make your change, add tests, and run the full test suite and the
   demo.
4. Update the README if you changed user-facing behaviour.
5. Open a pull request describing what changed, why, and how you
   tested it. Link the issue it addresses (e.g. `Closes #12`).

## Reporting bugs

Please use the bug report template and include your Python version, a
minimal example (ideally using the sample data or a tiny CSV/JSON
snippet), what you expected, and what actually happened.

By contributing, you agree that your contribution is licensed under
the project's [MIT License](LICENSE) and that you'll follow the
[Code of Conduct](CODE_OF_CONDUCT.md).
