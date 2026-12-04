# FandanGO - SQLite database library

[![OSV Scanner](https://github.com/FragmentScreen/fandanGO-db/actions/workflows/osv-scanner.yml/badge.svg)](https://github.com/FragmentScreen/fandanGO-db/actions/workflows/osv-scanner.yml)

A small library that provides a simple SQLite Database API for FandanGO plugins.

## Installation

Install using PIP:

```bash
# Install from PyPI
python3 -m pip install fandanGO-db

# Or install directly from the GitHub repository
python3 -m pip install git+https://github.com/FragmentScreen/fandanGO-db.git
```

## Configuration

The library expects a configuration file (e.g. `core.cfg` or `plugin.cfg`) containing the database location directory under the `[DDBB]` section.

### Sample `core.cfg` or `plugin.cfg`

```ini
[DDBB]
DDBB_PATH = /path/to/database/directory
```

## Usage

The library provides a simple `SQLiteDB` wrapper that opens and closes SQLite connections for database sessions, as well as models that implement CRUD operations for FandanGO's database tables.

`Project` manages data about the FandanGO projects. `ProjectInfo` manages metadata used by the plugins. Each of these will typically have its own separate SQLite database file. For example, the core plugin will have a database file containing project data, and the plugin manager will have a database file containing plugin metadata.

Project names must be unique. Initializing `Project` creates a unique index, including on existing databases; if existing names are duplicated, initialization raises `sqlite3.IntegrityError` until the duplicates are resolved.

Database session errors are printed and re-raised to the caller. For example, `Project.insert` raises `sqlite3.IntegrityError` for a duplicate name and `sqlite3.OperationalError` if an insert or commit fails because the database is locked or read-only. Callers must only report creation after the insert returns successfully.

A plugin may implement its own database structure by implementing a custom `Model` subclass.

### Connecting to a Database

```python
from pathlib import Path
from fGOdb import SQLiteDB

# Initialize the connection helper with the config file and target database file name
db = SQLiteDB(Path("path/to/core.cfg"), "project.db")
```

### Using Models

```python
from fGOdb import Project, ProjectInfo

# Initialize the model with the database helper
project_info = ProjectInfo(db)

# Set, get, list, and delete metadata
project_info.set("project1", "key1", "value1")
value = project_info.get("project1", "key1")
project_info.list_by_project("project1")
project_info.delete("project1", "key1")
```

## Development and Testing

To run the test suite locally:

1. Clone the repository and install the development dependencies:

   ```bash
   pip install -e .[dev]
   ```

2. Run tests with `pytest`:

   ```bash
   pytest
   ```

## Security Scanning

This repo uses [OSV Scanner](https://github.com/google/osv-scanner) for vulnerability detection.

**When it runs:**

- Daily at 03:00 UTC (full scan)
- On PRs targeting main (changed deps only)
- On push to main (full scan)

**If vulnerabilities are found:**

1. Check the [Security tab](../../security) for alerts
2. To ignore false positives, add entries to `osv-scanner.toml`:

   ```toml
   [[IgnoredVulns]]
   id = "GHSA-xxxx-xxxx-xxxx"
   reason = "Justification"
   ```

**References:**

- [OSV Scanner docs](https://google.github.io/osv-scanner/)
- [GitHub Action](https://github.com/google/osv-scanner-action)
- [OSV Database](https://osv.dev/)
