# Changelog

## 0.2.0rc2

- Treat `CONIN$` and `CONOUT$` as reserved console handle names,
  ignoring ASCII case and including dot extensions. Similar ordinary
  names such as `CONIN$-notes.txt` continue to pass.
- Label the updated rule policy `portable-v2`; JSON shape and exit status
  meanings are unchanged. Prior `portable-v1` findings remain comparable,
  with new findings limited to the added aliases.
- Add synthetic-tree and installed RC1/RC2 comparisons. No claim of
  Windows or macOS native checkout verification.

## 0.2.0rc1

- Add `--expect-commit` for CI jobs auditing an exact PR event SHA.
- Distinguish missing or mismatched commits/trees, cap raw tree output to
  64 MiB, and add a no-token public PR workflow and performance trial.

## 0.1.0

- Audit local commits, tags and trees for conservative portable-name issues.
