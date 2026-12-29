# Roles

## Service operator

- Charge: keep the forward service deployable and its gate green.
- Skills it runs: `coding_plan`, `coding_implementation`,
  `code_quality_review`.
- Checklist sections it executes: the repo gate in `check.py`.
- Loop form: no standing loop; work is manual, per change, gated
  by `python3 check.py` before landing.
