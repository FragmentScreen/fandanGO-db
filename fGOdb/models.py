"""Database model classes for the FandanGO SQLite library.

This module provides high-level, object-oriented wrappers around the low-level
`SQLiteDB` helper. Each model knows its own table schema and implements basic
CRUD operations that are useful for the library's public API.
"""

from typing import Union
from abc import ABC, abstractmethod
from typing import List, Tuple, Optional

from .conn import SQLiteDB
from .table import Table
from .col import TableCol


class Model(ABC):
    """Abstract base class for table-specific models.

    Sub-classes must implement ``_define_table`` to return a :class:`Table`
    describing the schema. The constructor creates the table if it does not
    already exist.

    Args:
        db: The :class:`SQLiteDB` connection wrapper.
    """

    def __init__(self, db: SQLiteDB):
        self._db = db
        self._table: Table = self._define_table()
        # Ensure the table exists in the .sqlite file.
        with self._db.connect() as connection:
            self._db.create_table(connection, self._table)

    @property
    def db(self) -> SQLiteDB:
        return self._db

    @property
    def table(self) -> Table:
        return self._table

    @abstractmethod
    def _define_table(self) -> Table:
        """Return the :class:`Table` definition for the model."""
        raise NotImplementedError

    def _session(self, error_message: str = "database error"):
        """Obtain a fresh cursor/connection pair via the SQLiteDB context manager."""
        return self._db.db_session(error_message)


class Project(Model):
    """Model for the ``project`` table.

    Columns:
        - project_name (TEXT, primary identifier)
        - start_date   (INTEGER, Unix timestamp)
        - plugin_manager (TEXT)

    Args:
        db: The :class:`SQLiteDB` connection wrapper.
    """

    def __init__(self, db: SQLiteDB):
        super().__init__(db)
        with self._db.connect() as connection:
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS project_name_unique ON project (project_name)"
            )

    def _define_table(self) -> Table:
        return Table(
            name="project",
            cols=[
                TableCol("project_name", "TEXT", False),
                TableCol("start_date", "INTEGER", False),
                TableCol("plugin_manager", "TEXT", False),
            ],
        )

    # ---------------------------------------------------------------------
    # CRUD operations
    # ---------------------------------------------------------------------
    def insert(self, project_name: str, start_date: int, plugin_manager: str) -> None:
        """Insert a new project row. Raises if the project already exists."""
        with self._session("could not insert project") as (cursor, connection):
            cursor.execute(
                "INSERT INTO project (project_name, start_date, plugin_manager) VALUES (?,?,?)",
                (project_name, start_date, plugin_manager),
            )
            connection.commit()

    def get(self, project_name: str) -> Optional[Tuple[str, int, str]]:
        """Return a single project row or ``None`` if it does not exist.
        The return value is ``(project_name, start_date, plugin_manager)``.
        """
        with self._session("could not fetch project") as (cursor, _):
            cursor.execute(
                "SELECT project_name, start_date, plugin_manager FROM project WHERE project_name = ?",
                (project_name,),
            )
            row = cursor.fetchone()
            return row if row else None

    def update(self, project_name: str, **kwargs) -> bool:
        """Update one or more fields of a project.
        ``kwargs`` may contain ``start_date`` and/or ``plugin_manager``.
        Returns ``True`` if a row was modified.
        """
        fields = []
        values = []
        if "start_date" in kwargs:
            fields.append("start_date = ?")
            values.append(kwargs["start_date"])
        if "plugin_manager" in kwargs:
            fields.append("plugin_manager = ?")
            values.append(kwargs["plugin_manager"])
        if not fields:
            return False
        values.append(project_name)
        sql = f"UPDATE project SET {', '.join(fields)} WHERE project_name = ?"
        with self._session("could not update project") as (cursor, connection):
            cursor.execute(sql, tuple(values))
            connection.commit()
            return cursor.rowcount > 0

    def delete(self, project_name: str) -> bool:
        """Delete a project row. Returns ``True`` if a row was removed."""
        with self._session("could not delete project") as (cursor, connection):
            cursor.execute("DELETE FROM project WHERE project_name = ?", (project_name,))
            connection.commit()
            return cursor.rowcount > 0

    def list_all(self) -> List[Tuple[str, int, str]]:
        """Return a list of all projects ordered by name."""
        with self._session("could not list projects") as (cursor, _):
            cursor.execute(
                "SELECT project_name, start_date, plugin_manager FROM project ORDER BY project_name"
            )
            return list(cursor.fetchall())


class ProjectInfo(Model):
    """Model for the ``project_info`` table.

    Columns:
        - project_name (TEXT)
        - key          (TEXT)
        - value        (TEXT)

    Args:
        db: The :class:`SQLiteDB` connection wrapper.
    """

    def __init__(self, db: SQLiteDB):
        super().__init__(db)

    def _define_table(self) -> Table:
        return Table(
            name="project_info",
            cols=[
                TableCol("project_name", "TEXT", False),
                TableCol("key", "TEXT", False),
                TableCol("value", "TEXT", False),
            ],
        )

    # ---------------------------------------------------------------------
    # CRUD / helper operations
    # ---------------------------------------------------------------------
    def set(self, project_name: str, key: str, value: str) -> None:
        """
        Insert or replace a metadata entry for a project.
        The table does not enforce uniqueness, so we simply ``INSERT`` - callers can
        decide whether to delete first if they need strict replacement.

        Args:
            project_name (str): The name of the project.
            key (str): The key of the metadata.
            value (str): The value of the metadata.
        """
        with self._session("could not set project info") as (cursor, connection):
            cursor.execute(
                "INSERT INTO project_info (project_name, key, value) VALUES (?,?,?)",
                (project_name, key, value),
            )
            connection.commit()

    def get(self, project_name: str, *key: str, all: bool = False) -> Optional[Union[str, List[str]]]:
        """
        Retrieve a single metadata value or ``None`` if missing.

        Args:
            project_name (str): The name of the project.
            *key (str): The key(s) of the metadata. Multiple keys are supported.
            all (bool): If True, return all values for the keys. If False, return only the first value (default).

        Returns:
            Optional[Union[str, List[str]]]: The value of the key or ``None`` if missing.
        """
        with self._session("could not get project info") as (cursor, _):
            placeholders = ",".join(["?"] * len(key))
            cursor.execute(
                f"SELECT value FROM project_info WHERE project_name = ? AND key IN ({placeholders}) ORDER BY ROWID DESC",
                (project_name, *key),
            )
            if all:
                rows = cursor.fetchall()
                return [row[0] for row in rows] if rows else None
            else:
                row = cursor.fetchone()
                return row[0] if row else None

    def list_by_project(self, project_name: str) -> List[Tuple[str, str]]:
        """
        Return all ``(key, value)`` pairs for a given project.

        Args:
            project_name (str): The name of the project.

        Returns:
            List[Tuple[str, str]]: A list of ``(key, value)`` pairs for the given project.
        """
        with self._session("could not list project info") as (cursor, _):
            cursor.execute(
                "SELECT key, value FROM project_info WHERE project_name = ?",
                (project_name,),
            )
            return list(cursor.fetchall())

    def delete(self, project_name: str, key: Optional[str] = None) -> int:
        """
        Delete metadata entries.
        If ``key`` is ``None`` all rows for the project are removed.
        Returns the number of rows deleted.

        Args:
            project_name (str): The name of the project.
            key (Optional[str]): The key of the metadata. If ``None`` all rows for the project are removed.

        Returns:
            int: The number of rows deleted.
        """
        with self._session("could not delete project info") as (cursor, connection):
            if key is None:
                cursor.execute(
                    "DELETE FROM project_info WHERE project_name = ?", (project_name,)
                )
            else:
                cursor.execute(
                    "DELETE FROM project_info WHERE project_name = ? AND key = ?",
                    (project_name, key),
                )
            connection.commit()
            return cursor.rowcount
