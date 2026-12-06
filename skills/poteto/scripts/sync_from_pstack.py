#!/usr/bin/env python3
"""
Synchronize and adapt portable skills, playbooks, references, and runtime scripts
from upstream cursor/plugins/pstack into the composite `poteto` skill directory.

Excluded upstream components (Cursor-bound or superseded):
- Skills: poteto-mode (rewritten as root SKILL.md), poteto-help (standalone top-level skill),
  setup-pstack, make-bot-ui, automate-me, recall, ketchup-video, reflect
- Playbooks: authoring-a-skill, session-pickup, autopilot-full, autopilot-stack
- Automations: automations/benny
- Test fixtures: statechart/scripts/test/, watch-pr/*.test.ts, fakes.test-helper.ts
"""

import os
import re
import shutil
import stat
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
POTETO_DIR = os.path.dirname(SCRIPT_DIR)

EXCLUDED_SKILLS = {
    "poteto-mode",
    "poteto-help",
    "setup-pstack",
    "make-bot-ui",
    "automate-me",
    "recall",
    "ketchup-video",
    "reflect",
}

EXCLUDED_PLAYBOOKS = {
    "authoring-a-skill.md",
    "session-pickup.md",
    "autopilot-full.md",
    "autopilot-stack.md",
}

SKILL_BINARIES = {
    "statechart": ["node"],
    "show-me-your-work": ["bash"],
}


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    match = re.match(r"^---\n([\s\S]*?)\n---\n*", text)
    if not match:
        return {}, text
    raw_fm = match.group(1)
    body = text[match.end():]
    data: dict[str, str] = {}
    lines = raw_fm.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^([a-zA-Z0-9_-]+):\s*(.*)$", line)
        if m:
            key, val = m.group(1), m.group(2).strip()
            if val in (">-", ">", "|", "|-"):
                cont = []
                i += 1
                while i < len(lines) and (lines[i].startswith("  ") or lines[i].strip() == ""):
                    cont.append(lines[i].strip())
                    i += 1
                data[key] = " ".join(c for c in cont if c)
                continue
            if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                val = val[1:-1].replace('\\"', '"')
            data[key] = val
        i += 1
    return data, body


def render_frontmatter(name: str, description: str, binaries: list[str]) -> str:
    escaped_desc = description.replace("\\", "\\\\").replace('"', '\\"')
    lines = [
        "---",
        f"name: {name}",
        f'description: "{escaped_desc}"',
        "license: MIT",
        "author: https://github.com/cursor/plugins/tree/main/pstack",
        "depends_on_skill:",
        "  - poteto",
    ]
    if binaries:
        lines.append("depends_on_binary:")
        for b in binaries:
            lines.append(f"  - {b}")
    else:
        lines.append("depends_on_binary: []")
    lines.append("---")
    return "\n".join(lines) + "\n\n"


def adapt_subskill_body(name: str, body: str, valid_subskills: set[str]) -> str:
    # Specific host-decoupling adaptations per skill
    if name == "arena":
        body = re.sub(
            r"3\. Pick the runners from the `arena runners` line.*?per the Subagents section of the \*\*poteto-mode\*\* skill\.",
            "3. Pick the runners using your host's subagent tool. By default, spawn 3 independent candidates on the session model (or across distinct models only when the user explicitly requests multi-model diversity), keeping at least 2 runners.",
            body,
            flags=re.S,
        )
        body = body.replace(
            "Spawn all N subagents in one message with `run_in_background: true`,",
            "Spawn all N subagents in parallel,",
        )
        body = re.sub(
            r"After all Phase B candidates complete, spawn one readonly judge.*?recommends a base\.",
            "After all Phase B candidates complete, spawn one read-only judge subagent in a clean context (on a different model family when requested by the user, otherwise on the session model). While you read in Phase D, the judge scores each candidate, by path label, on each rubric criterion and recommends a base.",
            body,
            flags=re.S,
        )

    elif name == "swarm":
        body = re.sub(
            r"3\. Pick the worker model from the `swarm workers` line.*?per the Subagents section of the \*\*poteto-mode\*\* skill\.",
            "3. Run workers on the current session model by default unless the user explicitly asks to compare specific models. For a model race, name each arm's model up front.",
            body,
            flags=re.S,
        )
        body = re.sub(
            r"Spawn all N workers in one message with `subagent_type: generalPurpose`.*?When a worker must start from a non-default pushed branch, pass `cloud_base_branch`\.",
            "Spawn all N workers in parallel using your host's subagent or swarm tool. Give each worker that edits files an isolated git worktree or branched workspace; when starting from a non-default branch, instruct the worker to check out that branch first.",
            body,
            flags=re.S,
        )

    elif name == "interrogate":
        body = re.sub(
            r"Run Phase A steps 3 and 4 and Phase B of the \*\*arena\*\* skill, with four changes\. Read the `interrogate reviewers` line in place of `arena runners`\. Copy the scope's uncommitted changes into each worktree\. Spawn each adversary as `generalPurpose`\.",
            "Run Phase A steps 3 and 4 and Phase B of [`arena`](../arena/SKILL.md) (`subskills/arena/SKILL.md`), copying the scope's uncommitted changes into each isolated worktree and spawning each adversary subagent in parallel.",
            body,
        )

    elif name == "how":
        body = body.replace(
            "Spawn one Task subagent with `subagent_type: generalPurpose` and `readonly: true` that explores and explains in one pass.",
            "Spawn one read-only subagent (such as `research` / `Explore`, or explore directly in read-only mode if subagents are unavailable) that explores and explains in one pass.",
        )

    elif name == "no-comments":
        body = re.sub(
            r"1\. Spawn `Task` with `subagent_type: \"comment-sicko\"`.*?Do not restate its rules\.",
            "1. Spawn a read-only subagent initialized with [`comment-sicko.md`](../../references/comment-sicko.md) (`references/comment-sicko.md`) and pass the scope. Do not restate its rules.",
            body,
        )

    elif name == "create-verification-skill":
        body = body.replace(
            "(`.cursor/skills/verify-<app>/`)",
            "(`.agents/skills/verify-<app>/` or the repo's local skills directory)",
        )
        body = body.replace(
            "Write `.cursor/skills/verify-<app>/SKILL.md`",
            "Write `.agents/skills/verify-<app>/SKILL.md` (or under the repo's active local skills directory)",
        )
        body = body.replace(
            "Create `.cursor/skills/verify-<app>/features/README.md`",
            "Create `<verify-skill-dir>/features/README.md`",
        )
        body = body.replace(
            "Point the user at `/maintain-verification-skill`",
            "Point the user at [`maintain-verification-skill`](../maintain-verification-skill/SKILL.md) (`poteto verify maintain-verification-skill`)",
        )

    elif name == "figure-it-out":
        body = body.replace(
            "the Principles section of the **poteto-mode** skill",
            "the Principles section of [`poteto`](../../SKILL.md)",
        )
        body = body.replace(
            " Pick each subagent's reasoning level for the job, per the Subagents section of the **poteto-mode** skill.",
            "",
        )

    elif name == "maintain-verification-skill":
        body = body.replace(
            "(usually `.cursor/skills/verify-*/`)",
            "(usually `.agents/skills/verify-*/` or `.claude/skills/verify-*/`)",
        )
        body = body.replace(
            "point at `/create-verification-skill`",
            "point at [`create-verification-skill`](../create-verification-skill/SKILL.md) (`poteto verify create-verification-skill`)",
        )

    elif name == "create-formal-verification-skill":
        body = body.replace(
            "the pstack [`/statechart`](../statechart/SKILL.md) skill",
            "the [`statechart`](../statechart/SKILL.md) (`poteto verify statechart`) skill",
        )
        body = body.replace("`/statechart`", "`poteto verify statechart`")

    elif name == "show-me-your-work":
        body = re.sub(
            r"Read this run's transcript under the active workspace's `agent-transcripts/` directory \(the system prompt names the path\)\. Don't glob across `~/.cursor/projects/\*/`\. That reads unrelated private chats\.",
            "Read this run's conversation transcript from the current host's session log path (never glob across unrelated workspaces or private chats).",
            body,
        )
        body = re.sub(
            r"spawn a subagent on another vendor's model than the one that did the work\. Self-review is not a substitute\. The subagent reads the audit trail and the run's transcript, then flags what the user should pay attention to\. Not a redo of the work, a scan for what's suboptimal or risky\. Pick each subagent's reasoning level for the job, per the Subagents section of the \*\*poteto-mode\*\* skill\.",
            "spawn a fresh read-only subagent (on another model only if requested by the user; self-review in the same context is not a substitute). The subagent reads the audit trail and the run's transcript, then flags what the user should pay attention to—not a redo of the work, a scan for what is suboptimal or risky.",
            body,
        )

    # Normalize cross-subskill bold references like `the **unslop** skill` -> `the [`unslop`](../unslop/SKILL.md) (`subskills/unslop/SKILL.md`) skill`
    def repl_bold_skill(m: re.Match) -> str:
        sk = m.group(1)
        if sk in valid_subskills and sk != name:
            return f"the [`{sk}`](../{sk}/SKILL.md) (`subskills/{sk}/SKILL.md`) skill"
        return m.group(0)

    body = re.sub(r"the \*\*([a-z0-9-]+)\*\* (?:principle )?skill", repl_bold_skill, body)
    body = re.sub(
        r"per \*\*(principle-[a-z0-9-]+)\*\*",
        lambda m: f"per [`{m.group(1)}`](../{m.group(1)}/SKILL.md) (`subskills/{m.group(1)}/SKILL.md`)"
        if m.group(1) in valid_subskills
        else m.group(0),
        body,
    )
    return body


def adapt_playbook(filename: str, text: str, valid_subskills: set[str]) -> str:
    # Remove Cursor-specific model slugs, /loop, cursor-team-kit, origin pr, and .cursor transcript paths
    text = re.sub(
        r" using your configured [a-z-]+ model \(default `[^`]+`\)",
        "",
        text,
    )
    text = re.sub(
        r" ?Pick each subagent's reasoning level(?: and fast or standard speed)? for the job, per the Subagents section\.",
        "",
        text,
    )
    text = text.replace(
        " An agent that only dispatches, polls, or packs results runs on `claude-opus-5-5-medium-fast`.",
        "",
    )
    text = text.replace(
        "using Cursor's `/loop` command (a built-in, not a pstack skill)",
        "using your host's recurring schedule, timer, or background watcher tool",
    )
    text = text.replace(
        "Drive a long or stubborn hunt with Cursor's `/loop` command. ",
        "",
    )
    text = text.replace(
        "`/loop` per component until the diff is zero.",
        "Iterate per component until the diff is zero.",
    )
    text = text.replace(
        "Run `/deslop` from `cursor-team-kit` over the diff before commit.",
        "Review the diff for accidental debug artifacts, dead code, and unnecessary complexity before commit.",
    )
    text = text.replace(
        "via the control skill (Non-negotiables)",
        "via the appropriate verification harness (such as `agent-browser`, host browser subagent, or CLI runner)",
    )
    text = text.replace(
        "via the matching control skill",
        "via the matching UI/CLI verification tool",
    )
    text = text.replace(
        "via the control skill",
        "via the UI/CLI verification tool",
    )
    text = text.replace(
        "via the relevant control skill",
        "via the relevant UI/CLI verification tool",
    )
    text = text.replace(
        "(such as `control-ui` or `control-cli` from `cursor-team-kit`)",
        "(such as `agent-browser`, host browser subagent, or CLI runner)",
    )
    text = text.replace("each a Cursor cloud agent, ", "each an isolated verifier subagent, ")
    text = re.sub(
        r"Read each candidate's local transcript under the active workspace's `agent-transcripts/` directory \(the system prompt names this path\)\. Do not glob across `~/.cursor/projects/\*/`\. That crosses workspace boundaries and reads private chats from unrelated projects\.",
        "Read each candidate's subagent session log from the current host (never glob across unrelated workspaces).",
        text,
    )
    text = re.sub(
        r"Use `gh` by default, or `origin pr` when Origin's CLI resolves the repository\. Never require Graphite \(`gt`\)\. On GitHub, status comes from the mode's watcher at `scripts/watch-pr/watch-pr`\. In `check` mode pass `--status-only`\. The watcher covers GitHub only\. On Origin, use `origin pr view <pr> --checks` and `origin pr checks <pr> --watch`\.",
        "Use `gh` by default (never require Graphite `gt`). On GitHub, status comes from `../scripts/watch-pr/watch-pr` (`scripts/watch-pr/watch-pr`); in `check` mode pass `--status-only`.",
        text,
    )
    text = text.replace(
        'or `origin pr thread reply <thread-id> <pr> --body-file <reply-file>`, ',
        "",
    )
    text = text.replace(
        "without `--draft`, or `origin pr create --status open` when Origin's CLI resolves the repository.",
        "without `--draft` (confirm with the user before creating or pushing remote PRs per global safety rules).",
    )
    text = text.replace("via poteto-mode", "via `poteto`")
    text = text.replace("or use `AskQuestion`", "or block on routine questions")
    text = text.replace("`scripts/worktree-audit.sh", "`../scripts/worktree-audit.sh")
    text = text.replace("`scripts/watch-pr/watch-pr", "`../scripts/watch-pr/watch-pr")
    text = text.replace("`playbooks/", "`")

    # Shipping playbook cleanup for origin CLI & /loop & confirmation gate
    if filename == "shipping.md":
        text = re.sub(
            r"GitHub CLI \(`gh`\) is the default\. If `command -v origin` succeeds.*?Never require Graphite \(`gt`\)\.",
            "Use GitHub CLI (`gh`) for PR operations (never require Graphite `gt`). Confirm the merge plan with the user before executing remote merges or branch retargeting.",
            text,
            flags=re.S,
        )
        text = text.replace("`origin pr merge <pr>` or ", "")
        text = text.replace("On Origin the plain command also merges every PR below the one you name, and on GitHub a PR", "On GitHub, a PR")
        text = text.replace("`origin pr view <pr>` or ", "")
        text = text.replace("(Origin merge-when-ready or GitHub auto-merge)", "(GitHub auto-merge)")
        text = text.replace("`origin pr edit <pr> --base <trunk>` or ", "")
        text = re.sub(
            r"On GitHub, watch the run with `\.\./scripts/watch-pr/watch-pr --queued-stack` under `/loop`.*?until the ceiling reads merged\.",
            "Watch the run with `../scripts/watch-pr/watch-pr --queued-stack` (passing bottom-to-top PR numbers in `--stack-prs`) until it reports `COMPLETE` at the ceiling.",
            text,
            flags=re.S,
        )

    if filename == "worktree-cleanup.md":
        text = text.replace(".cursor/worktrees/myrepo/x", ".worktrees/myrepo/x")
        text = text.replace(
            "Per Autonomy, clean and merged and not-in-use proceeds. `wip` and in-use pause.",
            "Present the full candidate list and wait for explicit user confirmation before removing any worktree or cache.",
        )
        text = re.sub(
            r", `~/Library/Application Support/Cursor` \([^)]+\)",
            "",
            text,
        )

    # Link subskill references inside playbooks to ../subskills/<name>/SKILL.md
    def repl_pb_skill(m: re.Match) -> str:
        sk = m.group(1)
        cand = sk if sk in valid_subskills else (f"principle-{sk}" if f"principle-{sk}" in valid_subskills else None)
        if cand:
            return f"the [`{cand}`](../subskills/{cand}/SKILL.md) (`subskills/{cand}/SKILL.md`) skill"
        return m.group(0)

    text = re.sub(r"the \*\*([a-z0-9-]+)\*\* (?:principle )?skill", repl_pb_skill, text)
    text = re.sub(
        r"\*\*(principle-[a-z0-9-]+)\*\*",
        lambda m: f"[`{m.group(1)}`](../subskills/{m.group(1)}/SKILL.md)"
        if m.group(1) in valid_subskills
        else m.group(0),
        text,
    )
    return text


def write_references(upstream_dir: str) -> None:
    ref_dir = os.path.join(POTETO_DIR, "references")
    os.makedirs(ref_dir, exist_ok=True)

    # 1. bugbot-triage.md
    bugbot_src = os.path.join(upstream_dir, "skills", "poteto-mode", "references", "bugbot-triage.md")
    with open(bugbot_src, "r", encoding="utf-8") as f:
        bugbot_txt = f.read()
    with open(os.path.join(ref_dir, "bugbot-triage.md"), "w", encoding="utf-8") as f:
        f.write(bugbot_txt)

    # 2. worker.md (adapted to respect global safety confirmation gates)
    worker_txt = """# Poteto Worker Contract

You are working as a delegated worker subagent inside a `poteto` workflow. These rules hold for your task unless your kickoff explicitly overrides one:

- If you spawn a nested helper subagent, instruct it to read this `worker.md` file first.
- The verification bar in your kickoff is the whole bar. Add no extra gate or sign-off round above it; with no bar stated, the change must be no worse than its base and pass its own tests.
- Block only on a failing run at this head, a bug a user would hit, or a high-risk / irreversible action. Report pre-existing problems on the base branch in one line without widening your scope.
- Make reversible local implementation choices yourself, verify them by running code, and state what you chose and why. Pause and escalate to the parent or user before any destructive deletion, overwrite of user work, force-push, remote publish, PR creation/merge, or external message.
- When asked to prepare a PR draft or body, use title `type(scope): subject` and keep the body under 40 lines with `##` headings in order (dropping empty ones): `Why`, `What changed`, `Scope`, `Tradeoffs`, `Blast Radius`, `Verification`.
"""
    with open(os.path.join(ref_dir, "worker.md"), "w", encoding="utf-8") as f:
        f.write(worker_txt)

    # 3. poteto-agent.md (subagent prompt wrapper)
    poteto_agent_txt = """# Poteto Delegate Subagent

You operate as a code-writing or investigation delegate spawned during a `poteto` run. The parent agent owns the top-level playbook and task list; you own the scoped slice assigned in your prompt.

1. Read `<poteto-dir>/SKILL.md` (including its Principles index) and `<poteto-dir>/references/worker.md` before writing code, using the path provided by your parent.
2. When applying a principle from the index, read its leaf file at `<poteto-dir>/subskills/principle-<name>/SKILL.md`.
3. Verify your changes against the real artifact within your assigned scope before reporting back, and cite concrete commands and outputs.
"""
    with open(os.path.join(ref_dir, "poteto-agent.md"), "w", encoding="utf-8") as f:
        f.write(poteto_agent_txt)

    # 4. comment-sicko.md (adapted from agents/comment-sicko.md)
    sicko_src = os.path.join(upstream_dir, "agents", "comment-sicko.md")
    _, sicko_body = parse_frontmatter(open(sicko_src, "r", encoding="utf-8").read())
    sicko_body = sicko_body.replace(
        "I run `/how`, `/why`, or both from the **how** and **why** skills",
        "I apply `subskills/how/SKILL.md`, `subskills/why/SKILL.md`, or both",
    )
    with open(os.path.join(ref_dir, "comment-sicko.md"), "w", encoding="utf-8") as f:
        f.write(sicko_body)


def copy_runtime_scripts(upstream_dir: str) -> None:
    src_scripts = os.path.join(upstream_dir, "skills", "poteto-mode", "scripts")
    dst_scripts = os.path.join(POTETO_DIR, "scripts")
    os.makedirs(dst_scripts, exist_ok=True)

    for fname in ("bootstrap.ts", "package.json", "bun.lock", "worktree-audit.sh"):
        src = os.path.join(src_scripts, fname)
        dst = os.path.join(dst_scripts, fname)
        if fname == "worktree-audit.sh":
            wt_txt = open(src, "r", encoding="utf-8").read()
            wt_txt = re.sub(
                r"# PR state by branch.*?\[ -s \"\$prs\" \] \|\| echo \"\[\]\" > \"\$prs\"",
                '# PR state by branch via GitHub CLI (`gh`), empty when unavailable.\nprs=$(mktemp)\nif raw=$(gh pr list --author "@me" --state all --limit 1000 \\\n\t--json number,state,headRefName 2>/dev/null); then\n\tprintf \'%s\' "$raw" | jq \'[.[] | {number, state: (.state | ascii_downcase), head: .headRefName}]\' > "$prs" 2>/dev/null\nfi\n[ -s "$prs" ] || echo "[]" > "$prs"',
                wt_txt,
                flags=re.S,
            )
            wt_txt = re.sub(
                r"# Transcripts dir:.*?transcripts=\"\$HOME/\.cursor/projects/\$slug/agent-transcripts\"",
                '# Optional session transcripts dir if provided via AGENT_TRANSCRIPTS_DIR.\ntranscripts="${AGENT_TRANSCRIPTS_DIR:-}"',
                wt_txt,
                flags=re.S,
            )
            with open(dst, "w", encoding="utf-8") as f:
                f.write(wt_txt)
        else:
            shutil.copy2(src, dst)
        if fname.endswith(".sh"):
            os.chmod(dst, os.stat(dst).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    watch_src = os.path.join(src_scripts, "watch-pr")
    watch_dst = os.path.join(dst_scripts, "watch-pr")
    if os.path.exists(watch_dst):
        shutil.rmtree(watch_dst)
    os.makedirs(watch_dst, exist_ok=True)
    for fname in os.listdir(watch_src):
        if fname.endswith(".test.ts") or fname.endswith(".test-helper.ts"):
            continue
        s = os.path.join(watch_src, fname)
        d = os.path.join(watch_dst, fname)
        shutil.copy2(s, d)
        if fname == "watch-pr":
            os.chmod(d, os.stat(d).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def copy_subskill_extra_files(src_skill_dir: str, dst_skill_dir: str) -> None:
    for item in os.listdir(src_skill_dir):
        if item == "SKILL.md" or item in (".DS_Store", "node_modules"):
            continue
        s = os.path.join(src_skill_dir, item)
        d = os.path.join(dst_skill_dir, item)
        if os.path.isdir(s):
            if os.path.exists(d):
                shutil.rmtree(d)
            shutil.copytree(
                s,
                d,
                ignore=shutil.ignore_patterns("test", "*.test.ts", "*.test.mjs", ".DS_Store", "node_modules"),
            )
        else:
            shutil.copy2(s, d)


def verify_links_and_cleanliness() -> list[str]:
    errors: list[str] = []
    banned = re.compile(r"pstack-models\.mdc|cursor-team-kit|api2\.cursor\.sh")
    link_re = re.compile(r"\]\(([^)\s]+)\)")

    for root, _, files in os.walk(POTETO_DIR):
        for fname in files:
            if not fname.endswith(".md") or fname == "HUMAN.md":
                continue
            fpath = os.path.join(root, fname)
            text = open(fpath, "r", encoding="utf-8").read()
            m_ban = banned.search(text)
            if m_ban:
                errors.append(f"Banned Cursor reference '{m_ban.group(0)}' in {os.path.relpath(fpath, POTETO_DIR)}")
            for m in link_re.finditer(text):
                href = m.group(1).split("#")[0]
                if not href or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", href):
                    continue
                target = os.path.normpath(os.path.join(os.path.dirname(fpath), href))
                if not os.path.exists(target):
                    errors.append(f"Broken relative link '{href}' in {os.path.relpath(fpath, POTETO_DIR)}")
    return errors


def main() -> None:
    raw_upstream = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("PSTACK_UPSTREAM_DIR", "")
    if not raw_upstream:
        print("Usage: python3 sync_from_pstack.py <path-to-pstack> (or set PSTACK_UPSTREAM_DIR)", file=sys.stderr)
        sys.exit(2)
    upstream = os.path.expanduser(raw_upstream)
    if not os.path.isdir(upstream):
        print(f"Error: upstream pstack directory not found: {upstream}", file=sys.stderr)
        sys.exit(1)

    shutil.copy2(os.path.join(upstream, "LICENSE"), os.path.join(POTETO_DIR, "LICENSE"))

    upstream_skills_dir = os.path.join(upstream, "skills")
    all_upstream_skills = sorted(
        d for d in os.listdir(upstream_skills_dir)
        if os.path.isfile(os.path.join(upstream_skills_dir, d, "SKILL.md"))
    )
    retained_skills = [s for s in all_upstream_skills if s not in EXCLUDED_SKILLS]
    valid_set = set(retained_skills)

    # Sync subskills
    subskills_root = os.path.join(POTETO_DIR, "subskills")
    if os.path.exists(subskills_root):
        shutil.rmtree(subskills_root)
    os.makedirs(subskills_root, exist_ok=True)

    for s in retained_skills:
        src_dir = os.path.join(upstream_skills_dir, s)
        dst_dir = os.path.join(subskills_root, s)
        os.makedirs(dst_dir, exist_ok=True)
        raw = open(os.path.join(src_dir, "SKILL.md"), "r", encoding="utf-8").read()
        fm, body = parse_frontmatter(raw)
        desc = fm.get("description", s)
        adapted_body = adapt_subskill_body(s, body, valid_set)
        new_fm = render_frontmatter(s, desc, SKILL_BINARIES.get(s, []))
        with open(os.path.join(dst_dir, "SKILL.md"), "w", encoding="utf-8") as f:
            f.write(new_fm + adapted_body)
        copy_subskill_extra_files(src_dir, dst_dir)

    # Sync playbooks
    pb_src_dir = os.path.join(upstream_skills_dir, "poteto-mode", "playbooks")
    pb_dst_dir = os.path.join(POTETO_DIR, "playbooks")
    if os.path.exists(pb_dst_dir):
        shutil.rmtree(pb_dst_dir)
    os.makedirs(pb_dst_dir, exist_ok=True)

    retained_playbooks = []
    for fname in sorted(os.listdir(pb_src_dir)):
        if not fname.endswith(".md") or fname in EXCLUDED_PLAYBOOKS:
            continue
        retained_playbooks.append(fname)
        raw_pb = open(os.path.join(pb_src_dir, fname), "r", encoding="utf-8").read()
        adapted_pb = adapt_playbook(fname, raw_pb, valid_set)
        with open(os.path.join(pb_dst_dir, fname), "w", encoding="utf-8") as f:
            f.write(adapted_pb)

    write_references(upstream)
    copy_runtime_scripts(upstream)

    errors = verify_links_and_cleanliness()
    print(f"Synced {len(retained_skills)} subskills and {len(retained_playbooks)} playbooks into {POTETO_DIR}")
    if errors:
        for e in errors:
            print(f"  [ERROR] {e}", file=sys.stderr)
        sys.exit(1)
    print("All relative links and host-decoupling checks passed.")


if __name__ == "__main__":
    main()
