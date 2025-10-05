# db.py
import sqlite3
import time
from datetime import datetime

# --- Database Setup ---
conn = sqlite3.connect("shots.db")
c = conn.cursor()

# Create table (value changed to INTEGER)
c.execute("""
CREATE TABLE IF NOT EXISTS shots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    value INTEGER NOT NULL,
    timestamp INTEGER NOT NULL,
    contested INTEGER DEFAULT 0,
    contested_date INTEGER,
    reverted INTEGER DEFAULT 0,
    reverted_by TEXT,
    reverted_date INTEGER,
    drinked INTEGER DEFAULT 0,
    drinked_by TEXT,
    drinked_date INTEGER,
    drinked_image TEXT
)
""")
conn.commit()

# --- Functions ---

def add_shot(name: str, value: int):
    """Add a new shot record."""
    c.execute("""
        INSERT INTO shots (name, value, timestamp)
        VALUES (?, ?, ?)
    """, (name, int(value), int(time.time())))
    conn.commit()


def mark_contested(shot_id: int):
    """Mark a shot as contested."""
    c.execute("""
        UPDATE shots
        SET contested = 1,
            contested_date = ?
        WHERE id = ?
    """, (int(time.time()), shot_id))
    conn.commit()


def revert_shot(shot_id: int, reverted_by: str):
    """Mark a shot as reverted."""
    c.execute("""
        UPDATE shots
        SET reverted = 1,
            reverted_by = ?,
            reverted_date = ?
        WHERE id = ?
    """, (reverted_by, int(time.time()), shot_id))
    conn.commit()


def mark_drinked(shot_id: int, drinked_by: str, drinked_image: str = None):
    """Mark a shot as drinked with optional image."""
    c.execute("""
        UPDATE shots
        SET drinked = 1,
            drinked_by = ?,
            drinked_date = ?,
            drinked_image = ?
        WHERE id = ?
    """, (drinked_by, int(time.time()), drinked_image, shot_id))
    conn.commit()


def total_value(name: str, include_reverted: bool = False) -> int:
    """Sum all shot values by name (optionally include reverted)."""
    if include_reverted:
        c.execute("SELECT SUM(value) FROM shots WHERE name = ?", (name,))
    else:
        c.execute("SELECT SUM(value) FROM shots WHERE name = ? AND reverted = 0", (name,))
    total = c.fetchone()[0]
    return int(total or 0)


def get_all_shots():
    """Get all shots sorted by timestamp."""
    c.execute("SELECT * FROM shots ORDER BY timestamp")
    return c.fetchall()


def get_shot_by_id(shot_id: int):
    """Fetch a shot by ID."""
    c.execute("SELECT * FROM shots WHERE id = ?", (shot_id,))
    return c.fetchone()


def get_last_shots(limit: int = 10):
    """Fetch the last N shots, newest first."""
    c.execute("SELECT * FROM shots ORDER BY timestamp DESC LIMIT ?", (limit,))
    return c.fetchall()


def get_shots_by_day(day: str):
    """Fetch all shots for a given day (YYYY-MM-DD)."""
    start = int(datetime.strptime(day, "%Y-%m-%d").timestamp())
    end = start + 86400  # +24h
    c.execute("""
        SELECT * FROM shots
        WHERE timestamp >= ? AND timestamp < ?
        ORDER BY timestamp
    """, (start, end))
    return c.fetchall()


def get_last_undrunk_shot():
    """
    Fetch the most recent shot that is not reverted and not yet drinked.
    Returns the shot row or None if not found.
    """
    c.execute("""
        SELECT * FROM shots
        WHERE reverted = 0 AND drinked = 0
        ORDER BY timestamp DESC
        LIMIT 1
    """)
    return c.fetchone()


def count_shots(include_reverted=False):
    """Return the count of all shots, optionally including reverted."""
    if include_reverted:
        c.execute("SELECT COUNT(*) FROM shots")
    else:
        c.execute("SELECT COUNT(*) FROM shots WHERE reverted = 0")
    return c.fetchone()[0] or 0


def count_reverted_shots():
    """Return the number of reverted shots."""
    c.execute("SELECT COUNT(*) FROM shots WHERE reverted = 1")
    return c.fetchone()[0] or 0


def top_shooter():
    """Return the user who added the most shots (not reverted)."""
    c.execute("""
        SELECT name, COUNT(*) as count
        FROM shots
        WHERE reverted = 0
        GROUP BY name
        ORDER BY count DESC
        LIMIT 1
    """)
    result = c.fetchone()
    return result if result else ("N/A", 0)


def get_last_drink_image():
    """Return the most recent drink image URL, if any."""
    c.execute("""
        SELECT drinked_image FROM shots
        WHERE drinked_image IS NOT NULL
        ORDER BY drinked_date DESC
        LIMIT 1
    """)
    result = c.fetchone()
    return result[0] if result else None



def sum_shot_values(include_reverted=False):
    """Return total sum of shot values."""
    if include_reverted:
        c.execute("SELECT SUM(value) FROM shots")
    else:
        c.execute("SELECT SUM(value) FROM shots WHERE reverted = 0")
    return int(c.fetchone()[0] or 0)


def my_stats(name: str):
    """
    Return user stats:
    - total_shots: number of shots added (all)
    - active_shots: number of shots not reverted
    - total_value: sum of active shot values
    - drink_count: number of shots drinked by this user
    - last_drink_image: latest drink image by this user
    """

    # Total shots added
    c.execute("SELECT COUNT(*) FROM shots WHERE name = ?", (name,))
    total_shots = c.fetchone()[0] or 0

    # Active (non-reverted) shots
    c.execute("SELECT COUNT(*), SUM(value) FROM shots WHERE name = ? AND reverted = 0", (name,))
    result = c.fetchone()
    active_shots = result[0] or 0
    total_value = int(result[1] or 0)

    # Drinks
    c.execute("SELECT COUNT(*) FROM shots WHERE drinked_by = ?", (name,))
    drink_count = c.fetchone()[0] or 0

    # Last drink image
    c.execute("""
        SELECT drinked_image
        FROM shots
        WHERE drinked_by = ? AND drinked_image IS NOT NULL
        ORDER BY drinked_date DESC
        LIMIT 1
    """, (name,))
    last_drink_image = c.fetchone()
    last_drink_image = last_drink_image[0] if last_drink_image else None

    return {
        "total_shots": total_shots,
        "active_shots": active_shots,
        "total_value": total_value,
        "drink_count": drink_count,
        "last_drink_image": last_drink_image
    }