---
name: color-tag
description: >-
  Organize Google Antigravity sidebar conversations by prefixing titles with
  per-project color emojis via the official ConversationService API. Supports
  listing projects, dry-run preview, tagging untagged conversations, assigning
  custom colors, and reverting from backups. Use when the user asks to color
  tag, categorize, organize, recolor, or revert sidebar conversation titles.
---

# AGY Color Tag

Use `scripts/agy_color_tag.py` inside the shell (where `ANTIGRAVITY_LS_ADDRESS`
and `ANTIGRAVITY_CSRF_TOKEN` are automatically available). Never touch Electron
binaries, app assets, or `~/.gemini/config/config.json`.

Resolve the script path relative to this plugin directory:
`<plugin_root>/scripts/agy_color_tag.py` (typically
`~/.gemini/config/plugins/agy-color-tag/scripts/agy_color_tag.py`).

## Common Workflows

1. **Inspect projects & untagged conversations**
   ```bash
   python -X utf8 "<plugin_root>/scripts/agy_color_tag.py" list
   ```
2. **Preview changes before writing (recommended first step)**
   ```bash
   python -X utf8 "<plugin_root>/scripts/agy_color_tag.py" tag --dry-run
   ```
3. **Tag all untagged conversations (auto-backs up titles first)**
   ```bash
   python -X utf8 "<plugin_root>/scripts/agy_color_tag.py" tag
   ```
4. **Assign a specific emoji (and optional label) to a project**
   ```bash
   python -X utf8 "<plugin_root>/scripts/agy_color_tag.py" set-color "<project-id>" "🟢" --label "Backend"
   python -X utf8 "<plugin_root>/scripts/agy_color_tag.py" tag --project "<project-id>" --recolor
   ```
5. **Revert titles from a backup snapshot**
   ```bash
   python -X utf8 "<plugin_root>/scripts/agy_color_tag.py" revert --backup "<backup-json-path>"
   ```

## Guardrails

- Always report the backup file path printed by `tag` so the user can revert
  in one command.
- Keep `color_map.json` and `backups/` local — never commit them to public git
  repositories.
- Do not install a `Stop` or `SessionStart` hook to call `ConversationService`
  directly: Antigravity hook subprocesses do not receive
  `ANTIGRAVITY_LS_ADDRESS` or `ANTIGRAVITY_CSRF_TOKEN`.
