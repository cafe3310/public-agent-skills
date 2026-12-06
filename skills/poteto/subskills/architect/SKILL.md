---
name: architect
description: "Sketch types, signatures, and module structure before code, then stay in the loop while implementation fills in. Use for /architect, 'architect this', 'design this', or non-trivial work where jumping to code would lock in the wrong shape."
license: MIT
author: https://github.com/cursor/plugins/tree/main/pstack
depends_on_skill:
  - poteto
depends_on_binary: []
---

# Architect

Before writing code, trace every system the change touches, then sketch two different shapes for it (types, signatures, module boundaries) and pick the one where each piece of state has one owner, each task has one way to do it, and callers need to know least. Redesign instead of patching if workarounds repeat.

For a large or contested design, run the [`arena`](../arena/SKILL.md) (`subskills/arena/SKILL.md`) skill instead of sketching alone.
