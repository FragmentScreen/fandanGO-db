# tests/test_conn_models.py
"""Unit tests for the SQLiteDB connection and the Project / ProjectInfo models."""

import configparser
import sqlite3
import pytest
from pathlib import Path

# Import the library under test
from fGOdb.conn import SQLiteDB
from fGOdb.models import Project, ProjectInfo

@pytest.fixture(scope="function")
def temp_db(tmp_path: Path):
    """Create a temporary SQLite database and a config file."""
    config_path = tmp_path / "db.cfg"
    ddbb_path = tmp_path / "out"
    ddbb_path.mkdir()
    config = configparser.ConfigParser()
    config["DDBB"] = {"DDBB_PATH": str(ddbb_path)}
    with open(config_path, "w") as f:
        config.write(f)

    # Models write to "<plugin_name>.sqlite" inside ddbb_path
    db_name = "test.sqlite"
    db_file = ddbb_path / db_name
    db = SQLiteDB(config_file=config_path, db_name=db_name)
    return db, db_file

def test_connection_and_table_creation(temp_db):
    db, db_file = temp_db

    with db.db_session() as (cur, conn):
        cur.execute("CREATE TABLE IF NOT EXISTS _probe (id INTEGER);")
        conn.commit()
        cur.execute("SELECT sqlite_version();")
        version = cur.fetchone()[0]
        assert version is not None
    assert db_file.exists()

@pytest.mark.parametrize("existing_table", [False, True])
def test_project_name_unique_index(temp_db, existing_table):
    db, _ = temp_db
    if existing_table:
        with db.connect() as conn:
            conn.execute(
                "CREATE TABLE project (project_name TEXT NOT NULL, "
                "start_date INTEGER NOT NULL, plugin_manager TEXT NOT NULL)"
            )

    Project(db)
    Project(db)

    with db.connect() as conn:
        indexes = conn.execute("PRAGMA index_list(project)").fetchall()
        assert any(index[1] == "project_name_unique" and index[2] == 1 for index in indexes)
        conn.execute("INSERT INTO project VALUES (?, ?, ?)", ("demo", 1, "default"))
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO project VALUES (?, ?, ?)", ("demo", 2, "other"))


def test_project_name_unique_index_rejects_existing_duplicates(temp_db):
    db, _ = temp_db
    with db.connect() as conn:
        conn.execute(
            "CREATE TABLE project (project_name TEXT NOT NULL, "
            "start_date INTEGER NOT NULL, plugin_manager TEXT NOT NULL)"
        )
        conn.executemany(
            "INSERT INTO project VALUES (?, ?, ?)",
            [("demo", 1, "default"), ("demo", 2, "other")],
        )

    with pytest.raises(sqlite3.IntegrityError):
        Project(db)

    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM project").fetchone()[0] == 2


def test_project_crud(temp_db):
    db, _ = temp_db
    project = Project(db)
    # Insert a new project
    project.insert(project_name="demo", start_date=1234567890, plugin_manager="default")
    # Retrieve it back
    fetched = project.get("demo")
    assert fetched[0] == "demo"
    assert fetched[1] == 1234567890
    assert fetched[2] == "default"
    # Update a field
    project.update("demo", plugin_manager="updated")
    updated = project.get("demo")
    assert updated[2] == "updated"
    # List projects – should contain exactly one entry
    all_projects = project.list_all()
    assert len(all_projects) == 1
    assert all_projects[0][0] == "demo"
    # Delete the project and ensure it disappears
    project.delete("demo")
    assert project.get("demo") is None


def test_project_insert_duplicate_raises(temp_db):
    db, _ = temp_db
    project = Project(db)
    project.insert("demo", 1, "default")

    with pytest.raises(sqlite3.IntegrityError):
        project.insert("demo", 2, "other")

    assert project.list_all() == [("demo", 1, "default")]


def test_project_insert_read_only_raises(temp_db, monkeypatch):
    db, db_file = temp_db
    project = Project(db)
    monkeypatch.setattr(
        db, "connect", lambda: sqlite3.connect(f"{db_file.as_uri()}?mode=ro", uri=True)
    )

    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        project.insert("demo", 1, "default")

    assert project.get("demo") is None


def test_project_insert_commit_locked_raises_and_rolls_back(temp_db, monkeypatch):
    db, db_file = temp_db
    project = Project(db)
    monkeypatch.setattr(db, "connect", lambda: sqlite3.connect(db_file, timeout=0))

    with sqlite3.connect(db_file) as reader:
        reader.execute("BEGIN")
        reader.execute("SELECT * FROM project").fetchall()
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            project.insert("demo", 1, "default")

    assert project.get("demo") is None


def test_project_info_crud(temp_db):
    db, _ = temp_db
    info = ProjectInfo(db)
    # Insert key/value pairs for a project
    info.set(project_name="demo", key="author", value="alice")
    info.set(project_name="demo", key="version", value="1.0")
    # Retrieve specific value
    author = info.get("demo", "author")
    assert author == "alice"
    # List all info for a project
    kv_pairs = info.list_by_project("demo")
    assert len(kv_pairs) == 2
    keys = {pair[0] for pair in kv_pairs}
    assert keys == {"author", "version"}
    # Delete a key
    info.delete("demo", key="version")
    assert info.get("demo", "version") is None
