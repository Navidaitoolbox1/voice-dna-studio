# Contributing

Thanks for helping improve Voice DNA Studio.

## Guidelines

1. **No personal media.** Do not commit WAV/MP3 samples, client files, or absolute home paths.
2. Keep defaults portable (`workspace/`, relative paths).
3. Identity-safe defaults: no pitch/tempo stacks in core paths.
4. Add or update docs when behavior changes.
5. Run lightweight tests:

```bash
pip install -e ".[dev]"
pytest -q
```

## PR checklist

- [ ] MIT headers / NOTICE untouched
- [ ] No PII or private paths
- [ ] Docs updated if CLI flags changed
- [ ] Tests pass (or new tests added for pure logic)

## Code of conduct

Be respectful. This is a small open toolkit for builders.
