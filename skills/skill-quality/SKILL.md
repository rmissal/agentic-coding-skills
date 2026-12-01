---
name: skill-quality
description: >-
  Use to audit the skill library for portability and functional-domain integrity
  — after editing any skill, before a release, or in CI. Runs
  scripts/skill_audit.py (no leaked paths/emails/brands, no hardcoded model IDs
  or tool names in prose, required metadata.domain, frontmatter validation) and
  reviews single-purpose scope discipline. Orthogonal to trigger grading
  (grade-skills).
user-invocable: true
metadata:
  domain: >-
    Guarding the library's portability and functional-domain integrity — no
    leaked context, no scope-creep, every skill in its declared domain.
---

# Skill Quality

The guardian that keeps the library what it claims to be: brand-neutral, portable,
and single-purpose — permanently, not just on the day it was extracted. Skills get
edited and self-improved over time; without a guard, coupling and scope-creep leak
back in. This skill is that guard.

It owns **one** of the three quality axes:
- **skill-quality** (this) — portability + functional-domain integrity.
- **grade-skills** — trigger/description correctness.
- **frontmatter validator** — YAML validity.

Each is orthogonal; this skill delegates frontmatter validity to the validator
rather than re-implementing it.

---

## Automated gates — `scripts/skill_audit.py`

Run on demand and in CI:

```bash
py -3 skills/skill-quality/scripts/skill_audit.py
```

It fails (exit 1) on any of:

1. **Leaked machine-local content** — absolute paths (`/Users/…`, `/home/…`,
   `C:\…`), email addresses, or OS usernames in any committed file. Placeholders
   (`/path/to/…`, `${HOME}`, `<your-username>`) are allowed.
2. **Brand / company terms** — matched against generic patterns plus an optional,
   adopter-supplied `portability-denylist.txt` at the repo root (one term per line).
   The committed repo ships **no** denylist of its own — staying brand-neutral even
   in its guard — so an adopter can add private terms without editing this skill.
3. **Hardcoded model IDs or tool/agent names in prose** — patterns like
   `claude-*`, `gpt-*`, `mcp__*`, or internal CLI names baked into `SKILL.md`,
   `agents/*.md`, or `rules/*.md` bodies. This scans **prose/bodies**, not
   `scripts/`.
4. **Missing `metadata.domain`** — every `SKILL.md` must declare its one-line
   functional domain. Absent domain → fail.
5. **Per-repo context files** — a skill that writes a bespoke per-repo context file
   (instead of reading the repo's own README/ARCHITECTURE/CLAUDE/CONTRIBUTING) is
   flagged. Per-repo context belongs in the repo's own docs; the only machine-local
   roster allowed is `projects-db.md`.
6. **Progressive disclosure cap** — every `SKILL.md` must stay at or below 500
   lines; bulky examples or per-language style sheets belong in `references/`.
7. **Plugin, hook & eval manifest integrity** — `plugin.json` uses only allowed
   top-level keys (`suggestedPrompts` ≤ 3), every local script referenced in
   `hooks.json` exists, and every skill ships a valid `evals/queries.json`.

Frontmatter validity for both `skills/**/SKILL.md` and `agents/*.md` is delegated
to `scripts/validate_skill_frontmatter.py` and folded in.

---

## Review rubric — the non-greppable qualities

Some qualities a regex can't check. When reviewing a skill (especially after a
self-improvement or optimization round), confirm by reading:

- **Single-purpose & in-domain.** Does the body still match the skill's declared
  `metadata.domain`? Self-improvement may *sharpen* a skill — clearer triggers,
  better examples, tighter prose — but must **never widen its scope**. A skill that
  has grown a second job needs splitting, not expanding.
- **General, not coupled.** Examples and prose stay generic. No reintroduced
  project-, tool-, or company-specific coupling that slipped past the regexes.
- **Multi-language / multi-project neutral.** The skill operates on whatever repo it
  runs in — no assumption of one language, one repo layout, or one toolchain.

If a change fails the rubric, the fix is to re-scope back to the declared domain, not
to update `metadata.domain` to match the creep. The domain is the contract; the body
serves it.

---

## When to run

- After editing or adding any skill.
- When reviewing a self-improvement / optimization change (the highest-risk moment
  for scope-creep).
- In CI on every PR (`scripts/skill_audit.py` runs alongside the frontmatter
  validator).
- Before a release, as a whole-library health check.

`skill-quality` is itself subject to its own gates — it is audited like every other
skill.
