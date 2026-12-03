## Summary

Describe the change and reference any related issue (`Closes #...`).

## Checklist

- [ ] Isolated temporary banks used for all tests; no personal databases or secrets included.
- [ ] `python -m pytest tests -q` passes inside `service/` (after `npm --prefix sdk-ts run build`).
- [ ] `python scripts/verify_clean_install.py` and `python scripts/verify_theory_loops.py` pass.
- [ ] `npm run check`, `npm test`, and `node --test service/sdk-ts/test/retrieve.test.mjs` pass.
- [ ] Updated documentation (`README.md` / `README.en.md` / `CHANGELOG.md`) if user-facing behavior changed.
