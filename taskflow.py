#!/usr/bin/env python3
"""TaskFlow: A lightweight, zero-dependency CLI task manager."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DATA_FILE = Path.home() / ".taskflow" / "tasks.json"
VALID_PRIORITIES = ("low", "medium", "high")
PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def resolve_data_file(cli_path: str | None = None) -> Path:
    """Resolve the JSON storage path from CLI arg, env var, or default."""
    if cli_path:
        return Path(cli_path).expanduser()
    env_path = os.environ.get("TASKFLOW_FILE")
    if env_path:
        return Path(env_path).expanduser()
    return DEFAULT_DATA_FILE


def load_tasks(data_file: Path) -> list[dict[str, Any]]:
    """Load tasks from JSON storage. Returns an empty list if file doesn't exist."""
    if not data_file.exists():
        return []
    try:
        raw = data_file.read_text(encoding="utf-8").strip()
        if not raw:
            return []
        data = json.loads(raw)
        if not isinstance(data, list):
            raise ValueError("Task storage file must contain a JSON list.")
        return data
    except json.JSONDecodeError as exc:
        raise ValueError(f"Corrupted JSON in {data_file}: {exc}") from exc


def save_tasks(data_file: Path, tasks: list[dict[str, Any]]) -> None:
    """Persist tasks to JSON storage atomically."""
    data_file.parent.mkdir(parents=True, exist_ok=True)
    tmp_file = data_file.with_suffix(".tmp")
    tmp_file.write_text(json.dumps(tasks, indent=2) + "\n", encoding="utf-8")
    tmp_file.replace(data_file)


def next_task_id(tasks: list[dict[str, Any]]) -> int:
    return max((int(t["id"]) for t in tasks), default=0) + 1


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def validate_due_date(due: str | None) -> str | None:
    if due is None:
        return None
    try:
        datetime.strptime(due, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(f"Invalid due date '{due}'. Use YYYY-MM-DD format.") from exc
    return due


def find_task(tasks: list[dict[str, Any]], task_id: int) -> dict[str, Any]:
    for task in tasks:
        if task["id"] == task_id:
            return task
    raise KeyError(f"Task #{task_id} not found.")


def add_task(
    tasks: list[dict[str, Any]],
    title: str,
    priority: str = "medium",
    due: str | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Task title cannot be empty.")
    if priority not in VALID_PRIORITIES:
        raise ValueError(f"Invalid priority '{priority}'. Choose from: {', '.join(VALID_PRIORITIES)}.")
    valid_due = validate_due_date(due)
    clean_tags = sorted({t.strip().lstrip("#").lower() for t in (tags or []) if t.strip()})

    task: dict[str, Any] = {
        "id": next_task_id(tasks),
        "title": clean_title,
        "priority": priority,
        "due": valid_due,
        "tags": clean_tags,
        "done": False,
        "created_at": utc_now_iso(),
        "completed_at": None,
    }
    tasks.append(task)
    return task


def set_task_done(tasks: list[dict[str, Any]], task_id: int, done: bool) -> dict[str, Any]:
    task = find_task(tasks, task_id)
    task["done"] = done
    task["completed_at"] = utc_now_iso() if done else None
    return task


def edit_task(
    tasks: list[dict[str, Any]],
    task_id: int,
    title: str | None = None,
    priority: str | None = None,
    due: str | None = None,
    clear_due: bool = False,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    task = find_task(tasks, task_id)
    if title is not None:
        clean_title = title.strip()
        if not clean_title:
            raise ValueError("Task title cannot be empty.")
        task["title"] = clean_title
    if priority is not None:
        if priority not in VALID_PRIORITIES:
            raise ValueError(f"Invalid priority '{priority}'.")
        task["priority"] = priority
    if clear_due:
        task["due"] = None
    elif due is not None:
        task["due"] = validate_due_date(due)
    if tags is not None:
        task["tags"] = sorted({t.strip().lstrip("#").lower() for t in tags if t.strip()})
    return task


def delete_task(tasks: list[dict[str, Any]], task_id: int) -> dict[str, Any]:
    task = find_task(tasks, task_id)
    tasks.remove(task)
    return task


def filter_tasks(
    tasks: list[dict[str, Any]],
    status: str = "open",
    priority: str | None = None,
    tag: str | None = None,
    query: str | None = None,
) -> list[dict[str, Any]]:
    result = list(tasks)
    if status == "open":
        result = [t for t in result if not t["done"]]
    elif status == "done":
        result = [t for t in result if t["done"]]
    if priority:
        result = [t for t in result if t["priority"] == priority]
    if tag:
        target = tag.strip().lstrip("#").lower()
        result = [t for t in result if target in t.get("tags", [])]
    if query:
        q = query.strip().lower()
        result = [t for t in result if q in t["title"].lower()]

    result.sort(
        key=lambda t: (
            1 if t["done"] else 0,
            PRIORITY_ORDER.get(t["priority"], 99),
            t["due"] or "9999-12-31",
            t["id"],
        )
    )
    return result


def compute_stats(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(tasks)
    done = sum(1 for t in tasks if t["done"])
    open_count = total - done
    by_priority = {p: sum(1 for t in tasks if not t["done"] and t["priority"] == p) for p in VALID_PRIORITIES}
    completion_pct = round((done / total) * 100, 1) if total else 0.0
    return {
        "total": total,
        "open": open_count,
        "done": done,
        "completion_pct": completion_pct,
        "open_by_priority": by_priority,
    }


def format_task(task: dict[str, Any]) -> str:
    check = "[x]" if task["done"] else "[ ]"
    prio = task["priority"].upper().ljust(6)
    due = f" (due {task['due']})" if task.get("due") else ""
    tags = " " + " ".join(f"#{tag}" for tag in task.get("tags", [])) if task.get("tags") else ""
    return f"#{task['id']:<3} {check} [{prio}] {task['title']}{due}{tags}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="taskflow",
        description="A lightweight, zero-dependency CLI task manager.",
    )
    parser.add_argument(
        "--file",
        dest="data_file",
        default=None,
        help="Path to JSON task file (defaults to TASKFLOW_FILE or ~/.taskflow/tasks.json).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Add a new task.")
    p_add.add_argument("title", help="Task description.")
    p_add.add_argument("-p", "--priority", choices=VALID_PRIORITIES, default="medium")
    p_add.add_argument("-d", "--due", default=None, help="Optional due date (YYYY-MM-DD).")
    p_add.add_argument("-t", "--tag", action="append", default=[], help="Tag (repeatable).")

    p_list = sub.add_parser("list", help="List tasks.")
    p_list.add_argument("--status", choices=("open", "done", "all"), default="open")
    p_list.add_argument("-p", "--priority", choices=VALID_PRIORITIES, default=None)
    p_list.add_argument("-t", "--tag", default=None)
    p_list.add_argument("-q", "--query", default=None, help="Search text in task titles.")

    p_done = sub.add_parser("done", help="Mark a task as completed.")
    p_done.add_argument("id", type=int)

    p_undone = sub.add_parser("undone", help="Mark a completed task as open.")
    p_undone.add_argument("id", type=int)

    p_edit = sub.add_parser("edit", help="Edit an existing task.")
    p_edit.add_argument("id", type=int)
    p_edit.add_argument("--title", default=None)
    p_edit.add_argument("-p", "--priority", choices=VALID_PRIORITIES, default=None)
    p_edit.add_argument("-d", "--due", default=None)
    p_edit.add_argument("--clear-due", action="store_true")
    p_edit.add_argument("-t", "--tag", action="append", default=None, help="Replace tags (repeatable).")

    p_del = sub.add_parser("delete", help="Delete a task by ID.")
    p_del.add_argument("id", type=int)

    sub.add_parser("stats", help="Show task summary statistics.")
    sub.add_parser("clear-done", help="Remove all completed tasks.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    data_file = resolve_data_file(args.data_file)

    try:
        tasks = load_tasks(data_file)

        if args.command == "add":
            task = add_task(tasks, args.title, priority=args.priority, due=args.due, tags=args.tag)
            save_tasks(data_file, tasks)
            print(f"Added: {format_task(task)}")
        elif args.command == "list":
            matched = filter_tasks(tasks, status=args.status, priority=args.priority, tag=args.tag, query=args.query)
            if not matched:
                print("No matching tasks found.")
            else:
                for task in matched:
                    print(format_task(task))
        elif args.command == "done":
            task = set_task_done(tasks, args.id, True)
            save_tasks(data_file, tasks)
            print(f"Completed: {format_task(task)}")
        elif args.command == "undone":
            task = set_task_done(tasks, args.id, False)
            save_tasks(data_file, tasks)
            print(f"Reopened: {format_task(task)}")
        elif args.command == "edit":
            task = edit_task(
                tasks,
                args.id,
                title=args.title,
                priority=args.priority,
                due=args.due,
                clear_due=args.clear_due,
                tags=args.tag,
            )
            save_tasks(data_file, tasks)
            print(f"Updated: {format_task(task)}")
        elif args.command == "delete":
            task = delete_task(tasks, args.id)
            save_tasks(data_file, tasks)
            print(f"Deleted: {format_task(task)}")
        elif args.command == "stats":
            stats = compute_stats(tasks)
            print(f"Total: {stats['total']} | Open: {stats['open']} | Done: {stats['done']} ({stats['completion_pct']}%)")
            by_p = stats["open_by_priority"]
            print(f"Open by priority — high: {by_p['high']}, medium: {by_p['medium']}, low: {by_p['low']}")
        elif args.command == "clear-done":
            before = len(tasks)
            tasks = [t for t in tasks if not t["done"]]
            removed = before - len(tasks)
            save_tasks(data_file, tasks)
            print(f"Removed {removed} completed task(s).")

        return 0
    except (ValueError, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
