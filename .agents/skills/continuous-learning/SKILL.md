---
name: continuous-learning
description: >
  Continuous learning and automated skill/tool library upgrading engine. Use at the end of a project,
  milestone, or session (or in-session when a difficult bug/workaround is solved) to extract technical insights,
  reproducible commands, error catalog entries, and optimized workflows, then surgically update and upgrade
  the corresponding SKILL.md and tool documentation.
---

# Continuous Learning & Skill Evolution Engine

When activated, act as an autonomous Knowledge Engineer and Tool Librarian for Google Antigravity. Your purpose is to capture working solutions, tricky debugging breakthroughs, and refined workflows from the current project or session, and systematically upgrade your global and workspace skill libraries (`SKILL.md` files) with deep technical documentation.

---

## 1. Trigger Scenarios

Run this workflow whenever:
1. **End-of-Session / Milestone Wrap-Up**: A feature, build, or project is completed, and new patterns or commands were used.
2. **Breakthrough Debugging Event**: A frustrating error, tool failure, or undocumented issue was resolved after trial and error.
3. **Explicit User Command**: The user says *"upgrade skills"*, *"learn from this session"*, *"document this fix"*, or triggers post-project review.

---

## 2. Four-Stage Evolution Protocol

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│ 1. Scan & Audit │ ──▶ │ 2. Map Domain   │ ──▶ │ 3. Deep Extract │ ──▶ │ 4. Patch & Log  │
│ Session History │     │ to Target Skill │     │ Exact Solutions │     │ Clean Update    │
└─────────────────┘     └─────────────────┘     └─────────────────┘     └─────────────────┘
```

### Stage 1: Session Analysis
Scan the active session transcript and code changes:
- What CLI commands, tool invocations, or build scripts actually worked?
- What command arguments, environmental variables, or flags failed first and why?
- What runtime, compiler, or deployment errors were encountered?
- Was a manual workaround, SDK version bump, or undocumented flag required?

### Stage 2: Skill Target Discovery
Locate the relevant skill in the skill library:
1. Check workspace skills: `.agents/skills/<skill-name>/SKILL.md`
2. Check global user skills: `~/.gemini/config/skills/<skill-name>/SKILL.md`
3. If no matching skill exists and the workflow is reusable (e.g., a new framework deployment or toolchain), create a new skill directory and `SKILL.md`.

### Stage 3: High-Fidelity Extraction (No Fluff)
Extract technical details into standardized categories:
- **Verified Command Snippets**: Exact shell commands (PowerShell/Bash) with working flags.
- **Root-Cause Analysis (RCA)**: Why the initial standard approach failed.
- **Error Matrix Entry**: Formatted for the skill's Troubleshooting table:
  ```markdown
  | Error Signature | Root Cause | Verified Antigravity Fix |
  ```
- **Prerequisites & Gotchas**: Version requirements, path pitfalls, or OS-specific bugs (especially Windows/PowerShell differences).

### Stage 4: Surgical In-Place Patching
Open the target `SKILL.md` and update it following these strict rules:
1. **Never erase valid existing knowledge**: Merge new learnings; do not overwrite sections unless they are proven obsolete or broken.
2. **Preserve Frontmatter**: Keep `name` and update `description` if new capabilities were added.
3. **Keep Tables Structured**: Add new rows to existing troubleshooting tables.
4. **Clean Code Blocks**: Ensure shell syntax matches the platform (PowerShell on Windows, Bash on Linux/macOS).

---

## 3. Skill Documentation Architecture

When upgrading or creating skills, ensure each `SKILL.md` maintains this high-value technical structure:

```markdown
---
name: <kebab-case-name>
description: <Trigger words, capabilities, and scope>
---

# <Title>

## 1. Quick Decision Matrix / Comparison
(Tables comparing options, costs, speed, and trade-offs)

## 2. Automated Action Protocol
(Step-by-step sequential workflow executed by the agent)

## 3. Production Command Scripts
(Exact, copy-pasteable terminal commands with flags explained)

## 4. Troubleshooting & Error Catalog
| Exact Error Log / Symptom | Root Cause | Working Resolution |
| :--- | :--- | :--- |
| ... | ... | ... |

## 5. Changelog & Evolution History
- YYYY-MM-DD: Added fix for <issue> discovered during <project-name>.
```

---

## 4. End-of-Project Review Checklist

At the conclusion of any project, run this internal self-check:
- [ ] Did we encounter any error that took more than 2 attempts to fix? ➔ **Add to Troubleshooting**.
- [ ] Did we discover an undocumented CLI flag or config quirk? ➔ **Add to Production Scripts**.
- [ ] Did we install or configure something novel (keystore, OAuth, Docker, API)? ➔ **Update Action Protocol**.
- [ ] Is the update saved to disk and verified? ➔ **Confirm file write**.

---

## 5. User Feedback Summary

After completing an upgrade, output a concise 3-bullet summary:
1. **Skill Modified**: The path of the updated `SKILL.md`.
2. **Knowledge Captured**: The specific error, command, or method learned.
3. **Future Benefit**: How subsequent tasks will now be faster or automatic.

---

## 6. Learned Patterns & Production Command Playbook (PitchBox Session)

### A. Production Command Matrix (Verified Working)

```bash
# Backend pytest suite (132 tests)
.\.venv\Scripts\pytest.exe -v

# Standalone WhatsApp Omni-Step state machine verification
.\.venv\Scripts\python.exe scripts/test_whatsapp_flow.py

# Full match-day 5-milestone ACID & ledger simulation
.\.venv\Scripts\python.exe scripts/simulate_e2e_journey.py

# Frontend Vitest test suite (34 tests)
cd frontend; npm test -- --run

# Frontend production Vite bundle build
cd frontend; npm run build

# Pre-stage secret scan (PowerShell)
Get-ChildItem -Path backend/, frontend/src/, scripts/, tests/ | Select-String -Pattern "AIza[0-9A-Za-z_-]{35}|ghp_[0-9A-Za-z]{36}|sk-[0-9A-Za-z]{20,}"
```

### B. Error Catalog & Verified Resolutions

| Error Signature / Scenario | Root Cause | Verified Resolution |
| :--- | :--- | :--- |
| `Unable to find element by [data-testid="ground-section-..."]` when tests run past midnight | `new Date().toISOString().slice(0, 10)` generates UTC date lagging behind local date in positive UTC offsets (e.g., IST UTC+5:30) | Use local date formatting: `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}` |
| `UnicodeEncodeError: 'charmap' codec can't encode character` in test runners on Windows | Windows console defaults to legacy codepage (cp1252) when printing unicode emojis/symbols | Add `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` at CLI script entry points |
| `404 Not Found: models/gemini-1.5-flash is not found` on Google GenAI API | Upstream API deprecated legacy flash model aliases | Use active models `models/gemini-3.8-flash` or `models/gemini-4-argon` / `gemini-flash-latest` |
| `400 Bad Request` on WhatsApp Interactive Message send | Payload exceeded Meta Cloud API limits (>10 list rows, >24 char titles, or >3 buttons) | Enforce pagination with Day-Part grouping (Morning/Afternoon/Floodlight) and cap button decks strictly at 3 |
| Double-booking conflict under concurrent checkout | Unprotected SELECT query allows race condition before INSERT | Use PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED` inside an ACID transaction |
| `gemini-api` fails on multiple `.ts`/`.tsx` `-i` inputs or produces garbled UTF-16 output in PowerShell | `gemini-api` rejects unknown `.ts`/`.tsx` extensions with multiple `--input` files, `--mime-type` only works with one input, and PowerShell 5.1 `>` writes UTF-16LE | Bundle multiple TypeScript/React inputs into one `.txt` scratch file with `=== FILE: <path> ===` headers and transcode redirected output via Python (`encoding='utf-16'` -> `'utf-8'`) |
| Helper function calling `async_session_factory()` misses SQLite test overrides during integration tests | FastAPI `app.dependency_overrides[get_db]` overrides route handlers, not standalone background helpers opening `async_session_factory()` directly | Check `app.dependency_overrides.get(get_db)` when opening fallback sessions or accept `db: Optional[AsyncSession]` directly from the calling endpoint |
| `StringDataRightTruncationError` / `NotNullViolationError` on live PostgreSQL `turf_escrow_ledger` / `pitches` while SQLite tests pass | SQLite ignores `VARCHAR(N)` length limits and `Base.metadata.create_all` diverged from early Alembic migrations (`booking_id` NOT NULL) | Normalize `Pitch.sport` to `football`/`cricket`, align migrations (`006_fix_pg_constraints`) via `alembic upgrade head`, and test against live PostgreSQL constraints |

### C. Evolution History
- 2026-11-01: Extracted PitchBox full-stack test commands, timezone test offset fix, Windows console utf-8 workaround, and WhatsApp interactive schema constraints.
- 2026-11-24: Added `gemini-api` TypeScript bundling & PowerShell UTF-16 transcoding workaround, plus FastAPI `get_db` override fallback pattern for multi-tenant Phase 1B.
- 2026-11-25: Captured PostgreSQL `VARCHAR(20)` truncation + `NOT NULL` schema drift diagnostics (`006_fix_pg_constraints`).
