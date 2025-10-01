import sqlite3
from datetime import datetime, timedelta
import json

class UserStatusManager:
    def __init__(self, db_path="chat_app.db"):
        self.db_path = db_path
        self.init_status_tables()
    
    def init_status_tables(self):
        """Initialize user status related tables"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # User status table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_status (
                    user_id INTEGER PRIMARY KEY,
                    status VARCHAR(20) DEFAULT 'offline',
                    last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    session_token VARCHAR(255),
                    connected_at TIMESTAMP NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                )
            ''')
            
            # Create indexes for better performance
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_user_status_status ON user_status(status)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_user_status_last_seen ON user_status(last_seen)')
            
            conn.commit()
    
    def set_user_online(self, user_id, session_token):
        """Set user as online when they connect"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Insert or update user status
            cursor.execute('''
                INSERT OR REPLACE INTO user_status (user_id, status, last_seen, session_token, connected_at)
                VALUES (?, 'online', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP)
            ''', (user_id, session_token))
            
            conn.commit()
            print(f"User {user_id} set to online")
    
    def set_user_offline(self, user_id):
        """Set user as offline when they disconnect"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                UPDATE user_status 
                SET status = 'offline', last_seen = CURRENT_TIMESTAMP, session_token = NULL
                WHERE user_id = ?
            ''', (user_id,))
            
            conn.commit()
            print(f"User {user_id} set to offline")
    
    def update_last_seen(self, user_id):
        """Update user's last seen timestamp (heartbeat)"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                UPDATE user_status 
                SET last_seen = CURRENT_TIMESTAMP
                WHERE user_id = ?
            ''', (user_id,))
            
            conn.commit()
    
    def get_all_users_with_status(self):
        """Get all users with their online/offline status"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT 
                    u.user_id,
                    u.username,
                    u.display_name,
                    COALESCE(us.status, 'offline') as status,
                    us.last_seen,
                    us.connected_at
                FROM users u
                LEFT JOIN user_status us ON u.user_id = us.user_id
                ORDER BY 
                    CASE WHEN us.status = 'online' THEN 0 ELSE 1 END,
                    u.display_name
            ''')
            
            users = []
            for row in cursor.fetchall():
                users.append({
                    'user_id': row[0],
                    'username': row[1],
                    'display_name': row[2],
                    'status': row[3],
                    'last_seen': row[4],
                    'connected_at': row[5]
                })
            
            return users
    
    def get_online_users(self):
        """Get only online users"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT 
                    u.user_id,
                    u.username,
                    u.display_name,
                    us.connected_at
                FROM users u
                JOIN user_status us ON u.user_id = us.user_id
                WHERE us.status = 'online'
                ORDER BY u.display_name
            ''')
            
            users = []
            for row in cursor.fetchall():
                users.append({
                    'user_id': row[0],
                    'username': row[1],
                    'display_name': row[2],
                    'connected_at': row[3]
                })
            
            return users
    
    def get_user_status(self, user_id):
        """Get specific user's status"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT status, last_seen FROM user_status WHERE user_id = ?
            ''', (user_id,))
            
            result = cursor.fetchone()
            if result:
                return {
                    'status': result[0],
                    'last_seen': result[1]
                }
            else:
                return {'status': 'offline', 'last_seen': None}
    
    def cleanup_stale_connections(self, timeout_minutes=5):
        """Mark users as offline if they haven't been seen for timeout_minutes"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Calculate cutoff time
            cutoff_time = datetime.now() - timedelta(minutes=timeout_minutes)
            
            cursor.execute('''
                UPDATE user_status 
                SET status = 'offline', session_token = NULL
                WHERE status = 'online' 
                AND last_seen < ?
            ''', (cutoff_time,))
            
            affected_rows = cursor.rowcount
            conn.commit()
            
            if affected_rows > 0:
                print(f"Marked {affected_rows} stale connections as offline")
            
            return affected_rows
    
    def is_user_online(self, user_id):
        """Check if specific user is online"""
        status = self.get_user_status(user_id)
        return status['status'] == 'online'