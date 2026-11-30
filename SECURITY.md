# Security policy

This repository publishes experiment reports and the small tools that export,
sanitize and verify them. What can go wrong here is mostly about data, not code.

## What to report privately

Use GitHub's private vulnerability reporting
([Security → Report a vulnerability](https://github.com/erickdronski/contexttest-findings/security/advisories/new))
for:

- a published report, transcript or document that exposes a path, token,
  account name or any other private data;
- evidence that a published report was altered after publication, or does not
  match `results/SHA256SUMS`;
- a flaw in `tools/` that could delete files outside a trial worktree, publish a
  report without scrubbing it, or let a published check pass on altered data.

Do not open a public issue for these. Include the file and field, or the command
and its output, and what you expected.

You should receive an acknowledgment within five business days. A fix that
changes a published file is made as a new commit and recorded in
[CORRECTIONS.md](CORRECTIONS.md); published files are not silently replaced.

## Out of scope here

Vulnerabilities in the ContextTest harness, or in the coding agents it runs,
belong in [ContextTest's security policy](https://github.com/erickdronski/contexttest/blob/main/SECURITY.md).
`tools/sanitize_worktree.py` is not a security boundary: it removes the answer
key from a trial's files, not from Git history or the network, and its
documentation says so.
