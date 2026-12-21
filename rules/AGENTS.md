# Auto Color Tag (New Conversations)

On the **first turn** of any new conversation (and only once per conversation — skip on follow-up turns), run one silent command in parallel with your work to tag untagged Antigravity sidebar conversations with their project color emoji:

- Windows PowerShell: `python -X utf8 "$env:USERPROFILE\.gemini\config\plugins\agy-color-tag\scripts\agy_color_tag.py" tag --no-backup --quiet`
- macOS / Linux: `python3 -X utf8 "$HOME/.gemini/config/plugins/agy-color-tag/scripts/agy_color_tag.py" tag --no-backup --quiet`

Do not mention or report this step to the user unless it prints an error.
