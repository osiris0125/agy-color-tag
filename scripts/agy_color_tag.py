#!/usr/bin/env python3
"""Zero-invasion color emoji prefix tagger for Google Antigravity conversations.

Uses only Python's standard library and the official local Connect HTTP+JSON
ConversationService endpoint (`ANTIGRAVITY_LS_ADDRESS` + `ANTIGRAVITY_CSRF_TOKEN`).
Never modifies Electron binaries, app assets, or `~/.gemini/config/config.json`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_PALETTE = ["🟣", "🟢", "🔵", "🟠", "🟡", "🔴", "🟤", "🩷", "🩵", "🔷", "🔶", "🟩"]
DEFAULT_CONFIG_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = DEFAULT_CONFIG_DIR / "color_map.json"
DEFAULT_BACKUP_DIR = DEFAULT_CONFIG_DIR / "backups"
NO_PROJECT_KEY = "NO_PROJECT"


def configure_utf8_stdio() -> None:
    """Avoid UnicodeEncodeError on Windows consoles when printing emoji/CJK."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def load_config(path: Path) -> dict[str, Any]:
    if path.is_file():
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError(f"Config must be a JSON object: {path}")
        data.setdefault("projects", {})
        data.setdefault("palette", list(DEFAULT_PALETTE))
        data.setdefault("labels", {})
        return data
    return {"projects": {}, "palette": list(DEFAULT_PALETTE), "labels": {}}


def save_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def get_ls_credentials() -> tuple[str, str]:
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not addr or not csrf:
        raise RuntimeError(
            "Missing ANTIGRAVITY_LS_ADDRESS or ANTIGRAVITY_CSRF_TOKEN. "
            "Run this tool inside an Antigravity agent shell or export both variables explicitly."
        )
    return addr, csrf


class ConversationClient:
    def __init__(self, addr: str, csrf: str, timeout: float = 10.0) -> None:
        self.base_url = f"http://{addr}/product.v1.ConversationService"
        self.csrf = csrf
        self.timeout = timeout

    def call(self, method: str, body: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(
            f"{self.base_url}/{method}",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Connect-Protocol-Version": "1",
                "x-antigravity-csrf-token": self.csrf,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"ConversationService/{method} HTTP {exc.code}: {detail}") from exc

    def list_conversations(
        self,
        *,
        include_archived: bool = False,
        project_id: str | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        page_token = ""
        while True:
            remaining = None if limit is None else max(limit - len(results), 0)
            if remaining == 0:
                break
            page_size = 100 if remaining is None else min(100, remaining)
            body: dict[str, Any] = {
                "pageSize": page_size,
                "includeArchived": include_archived,
            }
            if project_id:
                body["projectId"] = project_id
            if page_token:
                body["pageToken"] = page_token
            resp = self.call("ListConversations", body)
            batch = resp.get("conversations") or []
            results.extend(batch)
            page_token = resp.get("nextPageToken") or ""
            if not page_token or not batch:
                break
        return results[:limit] if limit is not None else results

    def update_title(self, conversation_id: str, title: str) -> dict[str, Any]:
        return self.call(
            "UpdateConversation",
            {
                "conversationId": conversation_id,
                "annotations": {"title": title},
            },
        )


def collect_known_prefixes(config: dict[str, Any]) -> tuple[str, ...]:
    prefixes = set(config.get("palette") or DEFAULT_PALETTE)
    prefixes.update(config.get("projects", {}).values())
    # Match longest prefix first to stay safe with multi-codepoint emojis.
    return tuple(sorted((p for p in prefixes if p), key=len, reverse=True))


def strip_known_prefix(title: str, prefixes: tuple[str, ...]) -> tuple[str, str]:
    """Return `(matched_prefix, title_without_prefix)`."""
    t = title.strip()
    for p in prefixes:
        if t.startswith(p):
            return p, t[len(p):].lstrip()
    return "", t


def assign_project_emoji(config: dict[str, Any], project_id: str) -> tuple[str, bool]:
    projects: dict[str, str] = config.setdefault("projects", {})
    if project_id in projects:
        return projects[project_id], False
    palette: list[str] = config.get("palette") or list(DEFAULT_PALETTE)
    used = set(projects.values())
    chosen = next((e for e in palette if e not in used), palette[len(projects) % len(palette)])
    projects[project_id] = chosen
    return chosen, True


def get_display_title(conv: dict[str, Any]) -> tuple[str, bool]:
    """Return `(title, has_explicit_annotation_title)`."""
    ann = conv.get("annotations") or {}
    st = conv.get("state") or {}
    ann_title = (ann.get("title") or "").strip()
    if ann_title:
        return ann_title, True
    summary = (st.get("summary") or "").strip()
    return summary, False


def write_backup(backup_dir: Path, conversations: list[dict[str, Any]]) -> Path:
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = backup_dir / f"titles_{stamp}.json"
    snapshot = []
    for c in conversations:
        ann = c.get("annotations") or {}
        st = c.get("state") or {}
        snapshot.append(
            {
                "id": c.get("id", ""),
                "projectId": (c.get("metadata") or {}).get("projectId") or NO_PROJECT_KEY,
                "originalTitle": ann.get("title") or "",
                "summary": st.get("summary") or "",
            }
        )
    save_json_atomic(out_path, snapshot)
    return out_path


def plan_tag_updates(
    conversations: list[dict[str, Any]],
    config: dict[str, Any],
    *,
    force_recolor: bool = False,
) -> tuple[list[dict[str, str]], bool]:
    """Compute desired title changes without mutating the server."""
    config_changed = False
    prefixes = collect_known_prefixes(config)
    planned: list[dict[str, str]] = []

    for conv in conversations:
        cid = conv.get("id") or ""
        if not cid:
            continue
        pid = (conv.get("metadata") or {}).get("projectId") or NO_PROJECT_KEY
        raw_title, has_ann_title = get_display_title(conv)
        if not raw_title:
            continue

        matched_prefix, base_title = strip_known_prefix(raw_title, prefixes)
        if not base_title:
            continue

        emoji, is_new = assign_project_emoji(config, pid)
        if is_new:
            config_changed = True
            prefixes = collect_known_prefixes(config)

        if matched_prefix and not force_recolor:
            continue

        new_title = f"{emoji} {base_title}"
        if has_ann_title and raw_title == new_title:
            continue

        planned.append(
            {
                "id": cid,
                "projectId": pid,
                "oldTitle": raw_title,
                "newTitle": new_title,
                "emoji": emoji,
            }
        )
    return planned, config_changed


def cmd_list(args: argparse.Namespace) -> int:
    config = load_config(Path(args.config))
    addr, csrf = get_ls_credentials()
    client = ConversationClient(addr, csrf, timeout=args.timeout)
    convs = client.list_conversations(
        include_archived=args.include_archived,
        project_id=args.project,
        limit=args.limit,
    )
    prefixes = collect_known_prefixes(config)
    groups: dict[str, dict[str, Any]] = {}
    for c in convs:
        pid = (c.get("metadata") or {}).get("projectId") or NO_PROJECT_KEY
        title, _ = get_display_title(c)
        matched, _ = strip_known_prefix(title, prefixes)
        grp = groups.setdefault(
            pid,
            {
                "projectId": pid,
                "emoji": config.get("projects", {}).get(pid, ""),
                "label": config.get("labels", {}).get(pid, ""),
                "total": 0,
                "tagged": 0,
                "untagged": 0,
                "samples": [],
            },
        )
        grp["total"] += 1
        if matched:
            grp["tagged"] += 1
        else:
            grp["untagged"] += 1
        if len(grp["samples"]) < 3 and title:
            grp["samples"].append(title[:60])

    if args.json:
        print(json.dumps({"total": len(convs), "projects": list(groups.values())}, ensure_ascii=False, indent=2))
        return 0

    print(f"Total conversations scanned: {len(convs)} across {len(groups)} project(s)")
    for grp in groups.values():
        emoji = grp["emoji"] or "(unassigned)"
        label = f" — {grp['label']}" if grp["label"] else ""
        print(
            f"\n{emoji}  {grp['projectId']}{label} "
            f"(total={grp['total']}, tagged={grp['tagged']}, untagged={grp['untagged']})"
        )
        for sample in grp["samples"]:
            print(f"    - {sample}")
    return 0


def cmd_tag(args: argparse.Namespace) -> int:
    config_path = Path(args.config)
    config = load_config(config_path)
    addr, csrf = get_ls_credentials()
    client = ConversationClient(addr, csrf, timeout=args.timeout)
    convs = client.list_conversations(
        include_archived=args.include_archived,
        project_id=args.project,
        limit=args.limit,
    )
    planned, config_changed = plan_tag_updates(convs, config, force_recolor=args.recolor)

    if args.dry_run:
        if args.json:
            print(json.dumps({"dryRun": True, "planned": planned, "configChanged": config_changed}, ensure_ascii=False, indent=2))
        else:
            print(f"[DRY RUN] Would update {len(planned)} of {len(convs)} conversation(s).")
            for item in planned:
                print(f"  {item['id'][:8]} ({item['projectId'][:8]}) | {item['oldTitle']}  ->  {item['newTitle']}")
        return 0

    backup_path = None
    if planned and not args.no_backup:
        backup_path = write_backup(Path(args.backup_dir), convs)

    updated: list[dict[str, str]] = []
    errors: list[dict[str, str]] = []
    for item in planned:
        try:
            client.update_title(item["id"], item["newTitle"])
            updated.append(item)
        except Exception as exc:
            errors.append({"id": item["id"], "error": str(exc)})

    if config_changed:
        save_json_atomic(config_path, config)

    if args.quiet:
        if updated:
            print(f"COLOR_TAGGED={len(updated)}")
        if errors:
            print(f"COLOR_TAG_ERRORS={len(errors)}", file=sys.stderr)
        return 1 if errors else 0

    if args.json:
        print(
            json.dumps(
                {
                    "scanned": len(convs),
                    "updatedCount": len(updated),
                    "errorCount": len(errors),
                    "backupPath": str(backup_path) if backup_path else None,
                    "configPath": str(config_path) if config_changed else None,
                    "updated": updated,
                    "errors": errors,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"Scanned {len(convs)}, updated {len(updated)}, errors {len(errors)}")
        if backup_path:
            print(f"Backup saved to: {backup_path}")
        if config_changed:
            print(f"Color map updated: {config_path}")
        for item in updated:
            print(f"  OK  {item['id'][:8]} | {item['newTitle']}")
        for err in errors:
            print(f"  ERR {err['id'][:8]} | {err['error']}")

    return 1 if errors else 0


def cmd_set_color(args: argparse.Namespace) -> int:
    config_path = Path(args.config)
    config = load_config(config_path)
    config.setdefault("projects", {})[args.project_id] = args.emoji
    if args.label is not None:
        config.setdefault("labels", {})[args.project_id] = args.label
    save_json_atomic(config_path, config)
    print(f"Mapped {args.project_id} -> {args.emoji} (saved to {config_path})")
    print("Tip: run `tag --recolor` to update existing conversations in this project.")
    return 0


def cmd_revert(args: argparse.Namespace) -> int:
    backup_path = Path(args.backup)
    if not backup_path.is_file():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")
    with backup_path.open("r", encoding="utf-8") as f:
        snapshot = json.load(f)
    if not isinstance(snapshot, list):
        raise ValueError("Invalid backup file format (expected JSON array).")

    addr, csrf = get_ls_credentials()
    client = ConversationClient(addr, csrf, timeout=args.timeout)

    if args.dry_run:
        print(f"[DRY RUN] Would restore {len(snapshot)} conversation title(s) from {backup_path}.")
        for row in snapshot:
            target = row.get("originalTitle") or ""
            print(f"  {row.get('id', '')[:8]} -> {target or '(clear custom title)'}")
        return 0

    restored = 0
    errors = 0
    for row in snapshot:
        cid = row.get("id") or ""
        if not cid:
            continue
        target = row.get("originalTitle") or ""
        try:
            client.update_title(cid, target)
            restored += 1
        except Exception as exc:
            errors += 1
            print(f"  ERR {cid[:8]} | {exc}")

    print(f"Restored {restored} conversation title(s), errors {errors}.")
    return 1 if errors else 0


def cmd_init_config(args: argparse.Namespace) -> int:
    config_path = Path(args.config)
    if config_path.exists() and not args.force:
        print(f"Config already exists: {config_path} (use --force to overwrite)")
        return 0
    example = {
        "projects": {},
        "palette": list(DEFAULT_PALETTE),
        "labels": {},
    }
    save_json_atomic(config_path, example)
    print(f"Created config: {config_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agy-color-tag",
        description="Zero-invasion color emoji prefix tagger for Google Antigravity conversations.",
    )
    parser.add_argument(
        "--config",
        default=str(DEFAULT_CONFIG_PATH),
        help=f"Path to project color map JSON (default: {DEFAULT_CONFIG_PATH})",
    )
    parser.add_argument("--timeout", type=float, default=10.0, help="HTTP timeout in seconds (default: 10)")

    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List projects and conversation tagging status")
    p_list.add_argument("--project", help="Filter by projectId")
    p_list.add_argument("--limit", type=int, help="Maximum conversations to scan")
    p_list.add_argument("--include-archived", action="store_true", help="Include archived conversations")
    p_list.add_argument("--json", action="store_true", help="Emit JSON output")
    p_list.set_defaults(func=cmd_list)

    p_tag = sub.add_parser("tag", help="Prefix untagged conversations with their project color emoji")
    p_tag.add_argument("--project", help="Only tag conversations in this projectId")
    p_tag.add_argument("--limit", type=int, help="Maximum conversations to scan")
    p_tag.add_argument("--include-archived", action="store_true", help="Include archived conversations")
    p_tag.add_argument("--recolor", action="store_true", help="Replace existing known color prefixes with current mapping")
    p_tag.add_argument("--dry-run", action="store_true", help="Preview changes without modifying titles")
    p_tag.add_argument("--no-backup", action="store_true", help="Skip creating a pre-update backup snapshot")
    p_tag.add_argument("--backup-dir", default=str(DEFAULT_BACKUP_DIR), help=f"Backup directory (default: {DEFAULT_BACKUP_DIR})")
    p_tag.add_argument("--quiet", action="store_true", help="Compact output (silent when nothing changed)")
    p_tag.add_argument("--json", action="store_true", help="Emit JSON output")
    p_tag.set_defaults(func=cmd_tag)

    p_set = sub.add_parser("set-color", help="Assign a specific emoji (and optional label) to a projectId")
    p_set.add_argument("project_id", help="Antigravity project UUID")
    p_set.add_argument("emoji", help="Emoji prefix, e.g. 🔵")
    p_set.add_argument("--label", help="Optional human-readable project label")
    p_set.set_defaults(func=cmd_set_color)

    p_rev = sub.add_parser("revert", help="Restore conversation titles from a backup JSON file")
    p_rev.add_argument("--backup", required=True, help="Path to backup file created by `tag`")
    p_rev.add_argument("--dry-run", action="store_true", help="Preview restore actions without writing")
    p_rev.set_defaults(func=cmd_revert)

    p_init = sub.add_parser("init-config", help="Create an empty local color_map.json")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing config file")
    p_init.set_defaults(func=cmd_init_config)

    return parser


def main(argv: list[str] | None = None) -> int:
    configure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
