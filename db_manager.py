import sqlite3
from datetime import datetime
import json

class ChatHistoryManager:
    def __init__(self, db_path="chat_app.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize chat-related tables"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Conversations table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS conversations (
                    conversation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_type VARCHAR(20) NOT NULL,
                    conversation_name VARCHAR(100),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    created_by INTEGER,
                    FOREIGN KEY (created_by) REFERENCES users(user_id)
                )
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS message_metadata (
                    metadata_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id INTEGER NOT NULL,
                    mime_type VARCHAR(100),
                    checksum VARCHAR(64),
                    original_filename VARCHAR(255),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (message_id) REFERENCES messages(message_id)
                )
            ''')
            # Conversation participants
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS conversation_participants (
                    participant_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    role VARCHAR(20) DEFAULT 'member',
                    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id),
                    FOREIGN KEY (user_id) REFERENCES users(user_id),
                    UNIQUE(conversation_id, user_id)
                )
            ''')
            
            # Messages table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS messages (
                    message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL,
                    sender_id INTEGER NOT NULL,
                    message_type VARCHAR(20) NOT NULL,
                    message_content TEXT,
                    file_name VARCHAR(255),
                    file_size INTEGER,
                    duration VARCHAR(20),
                    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    edited_at TIMESTAMP NULL,
                    is_deleted BOOLEAN DEFAULT FALSE,
                    reply_to_message_id INTEGER NULL,
                    expires_at DATETIME NULL,
                    is_ephemeral BOOLEAN DEFAULT FALSE,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id),
                    FOREIGN KEY (sender_id) REFERENCES users(user_id),
                    FOREIGN KEY (reply_to_message_id) REFERENCES messages(message_id)
                )
            ''')
            
            # Message read status
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS message_read_status (
                    read_status_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    read_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (message_id) REFERENCES messages(message_id),
                    FOREIGN KEY (user_id) REFERENCES users(user_id),
                    UNIQUE(message_id, user_id)
                )
            ''')
            
            # Create indexes
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_messages_conversation_sent_at ON messages(conversation_id, sent_at)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_messages_sender_sent_at ON messages(sender_id, sent_at)')
            
            conn.commit()
    
    def get_or_create_public_conversation(self):
        """Get or create the public chat room"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Check if public conversation exists
            cursor.execute('''
                SELECT conversation_id FROM conversations 
                WHERE conversation_type = 'public' AND conversation_name = 'Public Chat'
            ''')
            
            result = cursor.fetchone()
            if result:
                return result[0]
            
            # Create public conversation
            cursor.execute('''
                INSERT INTO conversations (conversation_type, conversation_name)
                VALUES ('public', 'Public Chat')
            ''')
            
            conversation_id = cursor.lastrowid
            conn.commit()
            return conversation_id
    
    def get_or_create_private_conversation(self, user1_id, user2_id):
        """Get or create private conversation between two users"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Check if private conversation already exists between these users
            cursor.execute('''
                SELECT c.conversation_id 
                FROM conversations c
                JOIN conversation_participants p1 ON c.conversation_id = p1.conversation_id
                JOIN conversation_participants p2 ON c.conversation_id = p2.conversation_id
                WHERE c.conversation_type = 'private'
                AND p1.user_id = ? AND p2.user_id = ?
            ''', (user1_id, user2_id))
            
            result = cursor.fetchone()
            if result:
                return result[0]
            
            # Create new private conversation
            cursor.execute('''
                INSERT INTO conversations (conversation_type, created_by)
                VALUES ('private', ?)
            ''', (user1_id,))
            
            conversation_id = cursor.lastrowid
            
            # Add both users as participants
            cursor.execute('''
                INSERT INTO conversation_participants (conversation_id, user_id)
                VALUES (?, ?), (?, ?)
            ''', (conversation_id, user1_id, conversation_id, user2_id))
            
            conn.commit()
            return conversation_id
    
    def add_user_to_public_chat(self, user_id):
        """Add user to public chat if not already added"""
        public_conv_id = self.get_or_create_public_conversation()
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Check if user is already in public chat
            cursor.execute('''
                SELECT participant_id FROM conversation_participants
                WHERE conversation_id = ? AND user_id = ?
            ''', (public_conv_id, user_id))
            
            if not cursor.fetchone():
                cursor.execute('''
                    INSERT INTO conversation_participants (conversation_id, user_id)
                    VALUES (?, ?)
                ''', (public_conv_id, user_id))
                conn.commit()
    
    def save_message(self, sender_id, conversation_id, message_type, message_content, 
                    file_name=None, file_size=None, duration=None, reply_to_message_id=None,
                    metadata=None, expires_in_seconds=None):
        expires_at = None
        is_ephemeral = False

        if expires_in_seconds:
            from datetime import datetime, timedelta
            expires_at = datetime.now() + timedelta(seconds=expires_in_seconds)
            is_ephemeral = True
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
        
            # Save main message
            cursor.execute('''
                INSERT INTO messages (
                    conversation_id, sender_id, message_type, message_content,
                    file_name, file_size, duration, reply_to_message_id,
                    expires_at, is_ephemeral
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (conversation_id, sender_id, message_type, message_content,
                  file_name, file_size, duration, reply_to_message_id,
                  expires_at, is_ephemeral))
        
            message_id = cursor.lastrowid
        
            # Save metadata if provided
            if metadata and message_type == 'file':
                cursor.execute('''
                    INSERT INTO message_metadata (
                        message_id, mime_type, checksum, original_filename
                    ) VALUES (?, ?, ?, ?)
                ''', (message_id, 
                     metadata.get('mime_type'),
                     metadata.get('checksum'),
                     file_name))
        
            conn.commit()
            return message_id
    
    def get_conversation_history(self, conversation_id, limit=50, offset=0):
        """Get message history for a conversation"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT 
                    m.message_id,
                    m.sender_id,
                    u.username,
                    u.display_name,
                    m.message_type,
                    m.message_content,
                    m.file_name,
                    m.file_size,
                    m.duration,
                    m.sent_at,
                    m.edited_at,
                    m.is_deleted,
                    m.reply_to_message_id
                FROM messages m
                JOIN users u ON m.sender_id = u.user_id
                WHERE m.conversation_id = ? AND m.is_deleted = FALSE
                ORDER BY m.sent_at DESC
                LIMIT ? OFFSET ?
            ''', (conversation_id, limit, offset))
            
            messages = []
            for row in cursor.fetchall():
                messages.append({
                    'message_id': row[0],
                    'sender_id': row[1],
                    'sender_username': row[2],
                    'sender_display_name': row[3],
                    'message_type': row[4],
                    'message_content': row[5],
                    'file_name': row[6],
                    'file_size': row[7],
                    'duration': row[8],
                    'sent_at': row[9],
                    'edited_at': row[10],
                    'is_deleted': row[11],
                    'reply_to_message_id': row[12]
                })
            
            # Reverse to get chronological order
            return list(reversed(messages))
    
    def get_user_conversations(self, user_id):
        """Get all conversations for a user"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT 
                    c.conversation_id,
                    c.conversation_type,
                    c.conversation_name,
                    c.created_at,
                    (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.conversation_id) as message_count,
                    (SELECT m.sent_at FROM messages m WHERE m.conversation_id = c.conversation_id ORDER BY m.sent_at DESC LIMIT 1) as last_message_time,
                    (SELECT m.message_content FROM messages m WHERE m.conversation_id = c.conversation_id ORDER BY m.sent_at DESC LIMIT 1) as last_message_content
                FROM conversations c
                JOIN conversation_participants cp ON c.conversation_id = cp.conversation_id
                WHERE cp.user_id = ?
                ORDER BY last_message_time DESC
            ''', (user_id,))
            
            conversations = []
            for row in cursor.fetchall():
                conv_data = {
                    'conversation_id': row[0],
                    'conversation_type': row[1],
                    'conversation_name': row[2],
                    'created_at': row[3],
                    'message_count': row[4],
                    'last_message_time': row[5],
                    'last_message_content': row[6]
                }
                
                # For private chats, get the other participant's name
                if row[1] == 'private':
                    cursor.execute('''
                        SELECT u.username, u.display_name
                        FROM users u
                        JOIN conversation_participants cp ON u.user_id = cp.user_id
                        WHERE cp.conversation_id = ? AND cp.user_id != ?
                    ''', (row[0], user_id))
                    
                    other_user = cursor.fetchone()
                    if other_user:
                        conv_data['other_user_username'] = other_user[0]
                        conv_data['other_user_display_name'] = other_user[1]
                        conv_data['conversation_name'] = other_user[1] or other_user[0]
                
                conversations.append(conv_data)
            
            return conversations
    
    def mark_messages_as_read(self, user_id, conversation_id, up_to_message_id=None):
        """Mark messages as read by user"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            if up_to_message_id:
                # Mark specific message and all previous unread messages as read
                cursor.execute('''
                    INSERT OR IGNORE INTO message_read_status (message_id, user_id)
                    SELECT message_id, ? FROM messages
                    WHERE conversation_id = ? AND message_id <= ? AND sender_id != ?
                ''', (user_id, conversation_id, up_to_message_id, user_id))
            else:
                # Mark all unread messages in conversation as read
                cursor.execute('''
                    INSERT OR IGNORE INTO message_read_status (message_id, user_id)
                    SELECT message_id, ? FROM messages
                    WHERE conversation_id = ? AND sender_id != ?
                    AND message_id NOT IN (
                        SELECT message_id FROM message_read_status WHERE user_id = ?
                    )
                ''', (user_id, conversation_id, user_id, user_id))
            
            conn.commit()
    
    def get_unread_message_count(self, user_id, conversation_id):
        """Get count of unread messages for user in conversation"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT COUNT(*) FROM messages m
                WHERE m.conversation_id = ? AND m.sender_id != ?
                AND m.message_id NOT IN (
                    SELECT mrs.message_id FROM message_read_status mrs
                    WHERE mrs.user_id = ?
                )
            ''', (conversation_id, user_id, user_id))
            
            return cursor.fetchone()[0]
    
    def delete_message(self, message_id, user_id):
        """Soft delete a message (only sender can delete)"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute('''
                UPDATE messages SET is_deleted = TRUE
                WHERE message_id = ? AND sender_id = ?
            ''', (message_id, user_id))
            
            return cursor.rowcount > 0
    
    def search_messages(self, user_id, search_term, conversation_id=None):
        """Search messages for a user"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            base_query = '''
                SELECT 
                    m.message_id, m.conversation_id, m.sender_id,
                    u.username, u.display_name, m.message_type,
                    m.message_content, m.sent_at
                FROM messages m
                JOIN users u ON m.sender_id = u.user_id
                JOIN conversation_participants cp ON m.conversation_id = cp.conversation_id
                WHERE cp.user_id = ? AND m.is_deleted = FALSE
                AND m.message_content LIKE ?
            '''
            
            params = [user_id, f'%{search_term}%']
            
            if conversation_id:
                base_query += ' AND m.conversation_id = ?'
                params.append(conversation_id)
            
            base_query += ' ORDER BY m.sent_at DESC LIMIT 100'
            
            cursor.execute(base_query, params)
            
            results = []
            for row in cursor.fetchall():
                results.append({
                    'message_id': row[0],
                    'conversation_id': row[1],
                    'sender_id': row[2],
                    'sender_username': row[3],
                    'sender_display_name': row[4],
                    'message_type': row[5],
                    'message_content': row[6],
                    'sent_at': row[7]
                })
            
            return results
    def delete_expired_messages(self):
        from datetime import datetime
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            query = """
              DELETE FROM messages 
              WHERE is_ephemeral = TRUE 
              AND expires_at IS NOT NULL 
              AND expires_at <= ?
            """
    
        cursor.execute(query, (datetime.now(),))
        deleted_count = cursor.rowcount
        self.conn.commit()
    
        return deleted_count
# Example usage
if __name__ == "__main__":
    chat_manager = ChatHistoryManager()
    
    # Simulate saving some messages
    print("Chat history manager initialized successfully!")