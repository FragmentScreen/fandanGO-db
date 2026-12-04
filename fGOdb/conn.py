import os
import configparser
import traceback
from pathlib import Path
from typing import Generator, Mapping, Tuple
from contextlib import contextmanager
from sqlite3 import dbapi2 as sqlite, Connection, Cursor
from .table import Table

class SQLiteDB:
    def __init__(self, config_file: Path, db_name: str):
        self._config = configparser.ConfigParser()
        self._config.read(config_file)
        # Expected config section DDBB with option DDBB_PATH
        self._db_path = self._config.get("DDBB", "DDBB_PATH")
        self._db_name = db_name

    @property
    def db_path(self) -> str:
        return self._db_path

    @property
    def db_name(self) -> str:
        return self._db_name

    @property
    def config(self) -> configparser.ConfigParser:
        return self._config

    def connect(self) -> Connection:
        """Open a SQLite connection to *name* inside the configured DDBB directory.

        Args:
            name: Filename of the SQLite database (e.g. ``"project.db"``).
        """
        path = os.path.join(self._db_path, self.db_name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return sqlite.connect(database=path)

    def close(self, connection: Connection):
        connection.close()

    def create_table(self, connection: Connection, table: Table):
        cursor = connection.cursor()
        cols = ", ".join([str(col) for col in table.cols])
        cursor.execute(f"CREATE TABLE IF NOT EXISTS {table.name} ({cols});")
        connection.commit()

    def update_table(self, connection: Connection, table: Table):
        cursor = connection.cursor()
        cursor.execute(
            f"UPDATE {table.name} SET key = ?, value = ? WHERE project_name = ?;",
            (table.key, table.value, table.project_name),
        )
        connection.commit()

    @contextmanager
    def db_session(
        self, error_message: str = "could not perform database action"
    ) -> Generator[Tuple[Cursor, Connection]]:
        """Context manager yielding ``(cursor, connection)`` for *db_name*.

        Args:
            error_message: Human-readable description logged on failure.
            db_name: Filename of the SQLite database.

        Yields:
            A tuple of (cursor, connection) if the database connection is successful.

        Raises:
            Exceptions from connecting or the session body after logging them.
        """
        connection = None
        try:
            connection = self.connect()
            yield connection.cursor(), connection
        except Exception as e:
            print(f"... {error_message} because of: {e}")
            if os.getenv("DEV") == "LOCAL":
                print(traceback.format_exc())
            raise
        finally:
            if connection:
                self.close(connection)
