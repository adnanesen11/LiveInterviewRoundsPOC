import aiosqlite
import json
from datetime import datetime
from typing import Optional, Dict, List

DB_PATH = "interview_sessions.db"

class SessionManager:
    def __init__(self):
        self.db_path = DB_PATH

    async def init_db(self):
        """Initialize database tables"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    job_description TEXT NOT NULL,
                    interview_plan TEXT,
                    depth_level TEXT DEFAULT 'standard',
                    target_duration INTEGER DEFAULT 30,
                    max_questions INTEGER DEFAULT 6,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'active'
                )
            """)

            # Add new columns if they don't exist (for existing databases)
            try:
                await db.execute("ALTER TABLE sessions ADD COLUMN depth_level TEXT DEFAULT 'standard'")
            except:
                pass
            try:
                await db.execute("ALTER TABLE sessions ADD COLUMN target_duration INTEGER DEFAULT 30")
            except:
                pass
            try:
                await db.execute("ALTER TABLE sessions ADD COLUMN max_questions INTEGER DEFAULT 6")
            except:
                pass

            await db.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
                )
            """)

            await db.commit()

    async def create_session(self, session_id: str, job_description: str, interview_plan: Dict,
                            depth_level: str = "standard", target_duration: int = 30, max_questions: int = 6):
        """Create a new interview session with config"""
        await self.init_db()

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """INSERT INTO sessions (session_id, job_description, interview_plan, depth_level, target_duration, max_questions)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (session_id, job_description, json.dumps(interview_plan), depth_level, target_duration, max_questions)
            )
            await db.commit()

    async def get_session(self, session_id: str) -> Optional[Dict]:
        """Get session by ID"""
        await self.init_db()

        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM sessions WHERE session_id = ?",
                (session_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if row:
                    # Convert Row to dict for easier access
                    row_dict = dict(row)
                    return {
                        "session_id": row_dict["session_id"],
                        "job_description": row_dict["job_description"],
                        "interview_plan": json.loads(row_dict["interview_plan"]) if row_dict["interview_plan"] else {},
                        "depth_level": row_dict.get("depth_level", "standard"),
                        "target_duration": row_dict.get("target_duration", 30),
                        "max_questions": row_dict.get("max_questions", 6),
                        "created_at": row_dict["created_at"],
                        "status": row_dict["status"]
                    }
                return None

    async def add_message(self, session_id: str, role: str, content: str):
        """Add a message to the conversation"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
                (session_id, role, content)
            )
            await db.commit()

    async def get_messages(self, session_id: str) -> List[Dict]:
        """Get all messages for a session"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT role, content, timestamp FROM messages WHERE session_id = ? ORDER BY timestamp",
                (session_id,)
            ) as cursor:
                rows = await cursor.fetchall()
                return [
                    {
                        "role": row["role"],
                        "content": row["content"],
                        "timestamp": row["timestamp"]
                    }
                    for row in rows
                ]

    async def update_session_status(self, session_id: str, status: str):
        """Update session status"""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE sessions SET status = ? WHERE session_id = ?",
                (status, session_id)
            )
            await db.commit()
