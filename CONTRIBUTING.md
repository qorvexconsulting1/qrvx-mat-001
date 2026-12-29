# Contributing

Useful contributions, roughly in order of value:

1. **A counterexample.** A delegation graph where `qrvx` gives the wrong answer.
2. **A realistic example** for `examples/`, with invented names only.
3. **A fix or a clearer explanation.**

## Set up

```bash
git clone https://github.com/qorvexconsulting1/qrvx-mat-001
cd qrvx-mat-001
pip install -e . pytest
python -m pytest tests/ tests_cli/
```

## Ground rules

- `tests/`, `results/`, `reports/`, `review/`, `lean/` and `latex/` back published claims. Open an issue before changing them.
- `qrvx/` stays free of runtime dependencies.
- `qrvx merge` must refuse what it does not model. A clear error beats a wrong "contained".
- New behaviour in the command line comes with a test in `tests_cli/`.
