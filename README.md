# TaskFlow

A lightweight, zero-dependency command-line task manager written in Python.

## Features

- Add, edit, complete, reopen, and delete tasks
- Set priorities (`low`, `medium`, `high`), optional due dates (`YYYY-MM-DD`), and tags
- Filter tasks by status, priority, tag, or search text
- View completion statistics
- Stores data locally in JSON (`~/.taskflow/tasks.json` by default)
- Zero third-party dependencies (Python standard library only)

## Requirements

- Python 3.10 or newer

## Usage

```bash
# Add tasks
python3 taskflow.py add "Write README" -p high -d 2026-12-20 -t docs
python3 taskflow.py add "Push project to GitHub" -p medium -t git

# List open tasks (sorted by priority and due date)
python3 taskflow.py list

# Filter tasks
python3 taskflow.py list --status all
python3 taskflow.py list -p high -t docs
python3 taskflow.py list -q "README"

# Update, complete, or reopen
python3 taskflow.py edit 1 --title "Polish README" -p medium
python3 taskflow.py done 1
python3 taskflow.py undone 1

# Stats and cleanup
python3 taskflow.py stats
python3 taskflow.py clear-done
python3 taskflow.py delete 2
```

Use a custom data file with `--file path/to/tasks.json` or the `TASKFLOW_FILE` environment variable.

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines on opening issues and pull requests.

## License

MIT License. See [LICENSE](LICENSE) for details.
