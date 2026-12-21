<p align="center">
  <img src="./assets/banner.svg" alt="agy-color-tag banner" width="100%" />
</p>

# agy-color-tag

**Zero-invasion color emoji prefix tagger for Google Antigravity sidebar conversations.**

English | [繁體中文](./README.zh-TW.md)

Every project in the Antigravity sidebar looks identical by default. `agy-color-tag` groups your conversations visually by assigning a persistent color emoji prefix (`🟣`, `🟢`, `🔵`, `🟠`, `🟡`, `🔴`, …) to each project's conversations using only Python's standard library and the official local `ConversationService` HTTP+JSON API.

- **Zero app modification** — never patches Electron ASAR bundles, binaries, or `~/.gemini/config/config.json`.
- **Survives app updates** — uses official conversation title annotations.
- **Zero dependencies** — pure Python 3.9+ standard library.
- **Auto-tags new conversations** — bundles a lightweight always-on plugin rule (`rules/AGENTS.md`) that silently runs `tag --no-backup --quiet` once on each new conversation's first turn.
- **Safe & reversible** — `--dry-run` preview, automatic timestamped backups before writes, and one-command `revert`.
- **Auto-assigns new projects** — unknown `projectId`s automatically get the next unused emoji from your customizable palette.

---

## Why CLI + Skill (and NOT a `Stop` Hook)?

You might wonder why this tool ships as a **CLI + Antigravity Skill** instead of a background `Stop` / `SessionStart` hook in `hooks.json`.

We tested this directly on Antigravity Desktop: **hook subprocesses do not receive `ANTIGRAVITY_LS_ADDRESS` or `ANTIGRAVITY_CSRF_TOKEN`**, so a hook cannot call `ConversationService` on its own. Agent shells *do* receive both environment variables, which makes the **CLI + `/color-tag` Skill** design reliable without hacks or app patching.

---

## Comparison with Community Sidebar Mods

| Tool | Approach | Visual Style | App Updates |
| :--- | :--- | :--- | :--- |
| **[`Antigravity_Better_Projects`](https://github.com/Vadson159/Antigravity_Better_Projects)** (fork of `Alexsander720/antigravity-color-labels`) | Community desktop mod | Full folder + chat HEX color fills, 4 fill styles, icon picker | May need re-applying after app updates |
| **`agy-color-tag`** (this repo) | Official `ConversationService` API + Skill | Color emoji prefix on conversation titles | Never breaks app files |

Choose a desktop mod if you want rich background tinting on project folders. Choose `agy-color-tag` if you want a **zero-invasion, auditable, pure-stdlib tool** that only touches official conversation titles.

---

## Quick Start

### Option 1: Install as an Antigravity Plugin (Recommended)

Clone into your global Antigravity plugins directory:

```bash
git clone https://github.com/osiris0125/agy-color-tag.git ~/.gemini/config/plugins/agy-color-tag
```

On Windows PowerShell:

```powershell
git clone https://github.com/osiris0125/agy-color-tag.git "$env:USERPROFILE\.gemini\config\plugins\agy-color-tag"
```

Then ask your Antigravity agent:
- `"List my Antigravity projects and their assigned color emojis"`
- `"Tag all untagged Antigravity conversations by project color"`
- Or invoke `/color-tag`.

### Option 2: Run the CLI Directly

Inside an Antigravity agent shell (or any shell exporting `ANTIGRAVITY_LS_ADDRESS` and `ANTIGRAVITY_CSRF_TOKEN`):

```bash
# 1. Inspect projects and tagging status
python -X utf8 scripts/agy_color_tag.py list

# 2. Preview changes without modifying anything
python -X utf8 scripts/agy_color_tag.py tag --dry-run

# 3. Tag all untagged conversations (creates a backup automatically)
python -X utf8 scripts/agy_color_tag.py tag

# 4. Customize a project's emoji and optional label
python -X utf8 scripts/agy_color_tag.py set-color "<project-uuid>" "🟢" --label "Backend"
python -X utf8 scripts/agy_color_tag.py tag --project "<project-uuid>" --recolor

# 5. Revert titles from a backup snapshot
python -X utf8 scripts/agy_color_tag.py revert --backup "backups/titles_20261221T020000Z.json"
```

---

## Configuration

Your local `color_map.json` and `backups/` directory are **gitignored** so personal project UUIDs and conversation titles are never committed.

See [config.example.json](./config.example.json) for the schema:

```json
{
  "projects": {
    "00000000-0000-0000-0000-000000000001": "🟣",
    "00000000-0000-0000-0000-000000000002": "🟢"
  },
  "palette": ["🟣", "🟢", "🔵", "🟠", "🟡", "🔴", "🟤", "🩷", "🩵", "🔷", "🔶", "🟩"],
  "labels": {
    "00000000-0000-0000-0000-000000000001": "Example AI Tools"
  }
}
```

### Customizing Icons & Semantic Mapping

You are not limited to colored circles (`🟣 🟢 🔵 …`) — **any Unicode emoji works** (`🤖 🏢 👥 🌐 💡 🔄`, geometric squares `🟪 🟩 🟦`, animals, etc.).

There are 3 ways to change icons:
1. **Ask your agent** — e.g., *"Assign semantic emojis based on what each project is about and recolor everything."*
2. **Edit `color_map.json` directly** — change the emoji values under `"projects"`, add human-readable names under `"labels"`, then run:
   ```bash
   python -X utf8 scripts/agy_color_tag.py tag --recolor
   ```
   > **Tip:** Keep old emojis inside `"palette"` when switching sets so `--recolor` strips the previous prefix cleanly instead of stacking two emojis. Add `--include-archived` if you also want pinned or archived conversations updated.
3. **Rename a single conversation** via the sidebar `⋮ → Rename` menu.

### CLI Options

- `--config <path>` — path to `color_map.json` (defaults to `<repo>/color_map.json`)
- `--timeout <sec>` — HTTP request timeout (default `10`)
- `list`: `--project`, `--limit`, `--include-archived`, `--json`
- `tag`: `--project`, `--limit`, `--include-archived`, `--recolor`, `--dry-run`, `--no-backup`, `--backup-dir`, `--json`
- `set-color <project_id> <emoji>`: `--label`
- `revert --backup <path>`: `--dry-run`
- `init-config`: `--force`

---

## Running Tests

No live Antigravity server is required; the test suite spins up a local mock Connect HTTP server:

```bash
python -m unittest discover -s tests -v
```

---

## Privacy & Security

- Zero external network calls (communicates strictly with your local `ANTIGRAVITY_LS_ADDRESS`).
- Zero telemetry, zero third-party packages.
- Local `color_map.json` and `backups/` are excluded in `.gitignore`.

## Companion Project

- **[agy-token-guard](https://github.com/osiris0125/agy-token-guard)** — Zero-token context budget monitor, inline per-turn token stats, and floating Windows HUD for Antigravity.

## License

[MIT](./LICENSE)
