"""Inicializa las tablas heredadas de AgendApp para una ejecución local SQLite."""
from pathlib import Path
import sqlite3


BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "agendapp_local.sqlite3"
SCHEMA = BASE_DIR / "sql" / "schema.sqlite.sql"


def main():
    with sqlite3.connect(DATABASE) as connection:
        connection.executescript(SCHEMA.read_text(encoding="utf-8"))
    print(f"Base local preparada: {DATABASE}")


if __name__ == "__main__":
    main()
