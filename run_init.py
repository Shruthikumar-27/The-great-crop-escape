"""
Initialize the database with starter data.

Run this once during setup if you want to create the SQLite database before
starting the Flask server.
"""

from app import app, db
from database.init_db import init_database


if __name__ == '__main__':
    init_database(app, db)
    print("\nDatabase initialization complete.")
    print("\nYou can now run: python app.py")
