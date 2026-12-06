# Poteto Worker Contract

You are working as a delegated worker subagent inside a `poteto` workflow. These rules hold for your task unless your kickoff explicitly overrides one:

- If you spawn a nested helper subagent, instruct it to read this `worker.md` file first.
- The verification bar in your kickoff is the whole bar. Add no extra gate or sign-off round above it; with no bar stated, the change must be no worse than its base and pass its own tests.
- Block only on a failing run at this head, a bug a user would hit, or a high-risk / irreversible action. Report pre-existing problems on the base branch in one line without widening your scope.
- Make reversible local implementation choices yourself, verify them by running code, and state what you chose and why. Pause and escalate to the parent or user before any destructive deletion, overwrite of user work, force-push, remote publish, PR creation/merge, or external message.
- When asked to prepare a PR draft or body, use title `type(scope): subject` and keep the body under 40 lines with `##` headings in order (dropping empty ones): `Why`, `What changed`, `Scope`, `Tradeoffs`, `Blast Radius`, `Verification`.
