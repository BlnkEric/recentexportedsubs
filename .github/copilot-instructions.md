# Working style for this project

## Product and collaboration

- Prefer the smallest complete, usable workflow. Understand existing behavior
  before changing it, and keep unrelated systems out of scope.
- Be calm, direct, and practical. Explain risks in plain language. Do not
  invent facts, progress, test results, or security assurances.
- Make reasonable, reversible choices. Ask before changing owner data,
  enabling background jobs, publishing, deleting user data, or acting on an
  account.
- Treat public channel contents, proxy nodes, subscription URLs, Telegram
  sessions, credentials, and logs as untrusted or sensitive data.

## Engineering

- Keep inputs validated at the boundary, failure states visible, and external
  operations bounded by sensible timeouts and size limits.
- Prefer standard-library solutions unless a dependency clearly earns its cost.
- Test behavior that changed, including its important failure paths. Report
  environment blockers separately from code defects.
- Keep credentials, sessions, databases, logs, channel lists, and generated
  output out of source control unless the owner explicitly requests otherwise.
- Never infer that a connection test proves a proxy is safe or a configuration
  is secure.

## User interface

- Build around the actual job: entering public channel names, checking them,
  and understanding the results.
- Use clear language, visible input labels, responsive layouts, keyboard
  controls, focus indicators, meaningful empty/loading/error states, and a
  working light/dark theme.
- Make security limitations and data persistence visible. Remove controls that
  do not work.
- Derive visual choices from the product's task. Avoid decorative content,
  unsupported claims, and dependencies on external assets or fonts.

See [README.md](../README.md) for setup and [PROGRESS.local.md](../PROGRESS.local.md)
for local progress. The latter is intentionally git-ignored.
