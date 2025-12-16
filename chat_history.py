"""
Chat history management using SQLite.
Stores conversation history per session and deletes when session ends.
"""
import sqlite3
import os
from datetime import datetime
from typing import List, Tuple, Optional
import threading

# Thread-safe lock for database operations
db_lock = threading.Lock()

# Database file path
DB_PATH = 'chat_history.db'


def init_db():
    """Initialize the SQLite database for chat history."""
    with db_lock:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                message TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        # Create index separately
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_session ON chat_history(session_id)
        ''')
        conn.commit()
        conn.close()


def add_message(session_id: str, role: str, message: str):
    """Add a message to the chat history."""
    with db_lock:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO chat_history (session_id, role, message, timestamp)
            VALUES (?, ?, ?, ?)
        ''', (session_id, role, message, datetime.now()))
        conn.commit()
        conn.close()


def get_history(session_id: str, limit: int = 20) -> List[Tuple[str, str]]:
    """
    Get conversation history for a session.
    Returns list of (role, message) tuples.
    """
    with db_lock:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT role, message 
            FROM chat_history 
            WHERE session_id = ? 
            ORDER BY timestamp ASC 
            LIMIT ?
        ''', (session_id, limit))
        history = cursor.fetchall()
        conn.close()
        return history


def clear_history(session_id: str):
    """Delete all messages for a session."""
    with db_lock:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM chat_history WHERE session_id = ?', (session_id,))
        conn.commit()
        conn.close()


def cleanup_old_sessions(days: int = 1):
    """Delete sessions older than specified days."""
    with db_lock:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            DELETE FROM chat_history 
            WHERE timestamp < datetime('now', '-' || ? || ' days')
        ''', (days,))
        conn.commit()
        conn.close()


# Initialize database on import
init_db()

