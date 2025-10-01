import sqlite3
import hashlib
import secrets
import uuid
from datetime import datetime
import os

class UserAuthenticationSystem:
    def __init__(self, db_path="chat_app.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize the database with required tables"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Create users table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    email VARCHAR(100) UNIQUE,
                    display_name VARCHAR(100),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_online BOOLEAN DEFAULT FALSE
                )
            ''')
            
            # Create user_sessions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_sessions (
                    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    session_token VARCHAR(255) UNIQUE NOT NULL,
                    ip_address VARCHAR(45),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT TRUE,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                )
            ''')
            
            conn.commit()
    
    def hash_password(self, password):
        """Hash password with salt"""
        # Generate a random salt
        salt = secrets.token_hex(32)
        # Hash password with salt
        password_hash = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
        # Return salt + hash
        return salt + password_hash.hex()
    
    def verify_password(self, password, stored_hash):
        """Verify password against stored hash"""
        # Extract salt (first 64 characters)
        salt = stored_hash[:64]
        # Extract hash (remaining characters)
        stored_password_hash = stored_hash[64:]
        # Hash the provided password with the same salt
        password_hash = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
        # Compare hashes
        return password_hash.hex() == stored_password_hash
    
    def register_user(self, username, password, email=None, display_name=None):
        """Register a new user"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Check if username already exists
                cursor.execute("SELECT user_id FROM users WHERE username = ?", (username,))
                if cursor.fetchone():
                    return {"success": False, "message": "Username already exists"}
                
                # Check if email already exists (if provided)
                if email:
                    cursor.execute("SELECT user_id FROM users WHERE email = ?", (email,))
                    if cursor.fetchone():
                        return {"success": False, "message": "Email already exists"}
                
                # Hash password
                password_hash = self.hash_password(password)
                
                # Insert new user
                cursor.execute('''
                    INSERT INTO users (username, password_hash, email, display_name)
                    VALUES (?, ?, ?, ?)
                ''', (username, password_hash, email, display_name or username))
                
                user_id = cursor.lastrowid
                conn.commit()
                
                return {
                    "success": True, 
                    "message": "User registered successfully",
                    "user_id": user_id
                }
                
        except Exception as e:
            return {"success": False, "message": f"Registration failed: {str(e)}"}
    
    def login_user(self, username, password, ip_address=None):
        """Login user and create session"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Get user details
                cursor.execute('''
                    SELECT user_id, password_hash, display_name, is_online
                    FROM users WHERE username = ?
                ''', (username,))
                
                user_data = cursor.fetchone()
                if not user_data:
                    return {"success": False, "message": "Invalid username or password"}
                
                user_id, stored_hash, display_name, is_online = user_data
                
                # Verify password
                if not self.verify_password(password, stored_hash):
                    return {"success": False, "message": "Invalid username or password"}
                
                # Check if user is already online (prevent multiple sessions)
                if is_online:
                    cursor.execute('''
                    UPDATE user_sessions SET is_active = FALSE 
                    WHERE user_id = ? AND is_active = TRUE
                ''', (user_id,))
                
                # Set user offline first
                cursor.execute('''
                    UPDATE users SET is_online = FALSE 
                    WHERE user_id = ?
                ''', (user_id,))
                    
                
                # Generate session token
                session_token = str(uuid.uuid4())
                
                # Create session
                cursor.execute('''
                    INSERT INTO user_sessions (user_id, session_token, ip_address)
                    VALUES (?, ?, ?)
                ''', (user_id, session_token, ip_address))
                
                # Update user online status
                cursor.execute('''
                    UPDATE users SET is_online = TRUE, last_seen = CURRENT_TIMESTAMP
                    WHERE user_id = ?
                ''', (user_id,))
                
                conn.commit()
                
                return {
                    "success": True,
                    "message": "Login successful",
                    "user_id": user_id,
                    "username": username,
                    "display_name": display_name,
                    "session_token": session_token
                }
                
        except Exception as e:
            return {"success": False, "message": f"Login failed: {str(e)}"}
    
    def logout_user(self, session_token):
        """Logout user and invalidate session"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Get user_id from session
                cursor.execute('''
                    SELECT user_id FROM user_sessions 
                    WHERE session_token = ? AND is_active = TRUE
                ''', (session_token,))
                
                result = cursor.fetchone()
                if not result:
                    return {"success": False, "message": "Invalid session"}
                
                user_id = result[0]
                
                # Deactivate session
                cursor.execute('''
                    UPDATE user_sessions SET is_active = FALSE
                    WHERE session_token = ?
                ''', (session_token,))
                
                # Update user offline status
                cursor.execute('''
                    UPDATE users SET is_online = FALSE, last_seen = CURRENT_TIMESTAMP
                    WHERE user_id = ?
                ''', (user_id,))
                
                conn.commit()
                
                return {"success": True, "message": "Logout successful"}
                
        except Exception as e:
            return {"success": False, "message": f"Logout failed: {str(e)}"}
    
    def validate_session(self, session_token):
        """Validate if session token is active"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT u.user_id, u.username, u.display_name
                    FROM users u
                    JOIN user_sessions s ON u.user_id = s.user_id
                    WHERE s.session_token = ? AND s.is_active = TRUE
                ''', (session_token,))
                
                result = cursor.fetchone()
                if result:
                    # Update last activity
                    cursor.execute('''
                        UPDATE user_sessions SET last_activity = CURRENT_TIMESTAMP
                        WHERE session_token = ?
                    ''', (session_token,))
                    conn.commit()
                    
                    return {
                        "success": True,
                        "user_id": result[0],
                        "username": result[1],
                        "display_name": result[2]
                    }
                else:
                    return {"success": False, "message": "Invalid or expired session"}
                    
        except Exception as e:
            return {"success": False, "message": f"Session validation failed: {str(e)}"}
    
    def get_user_by_username(self, username):
        """Get user details by username"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT user_id, username, display_name, email, is_online, last_seen
                    FROM users WHERE username = ?
                ''', (username,))
                
                result = cursor.fetchone()
                if result:
                    return {
                        "success": True,
                        "user_id": result[0],
                        "username": result[1],
                        "display_name": result[2],
                        "email": result[3],
                        "is_online": result[4],
                        "last_seen": result[5]
                    }
                else:
                    return {"success": False, "message": "User not found"}
                    
        except Exception as e:
            return {"success": False, "message": f"User lookup failed: {str(e)}"}

# Example usage
if __name__ == "__main__":
    auth = UserAuthenticationSystem()
    
    # Register a user
    result = auth.register_user("john_doe", "mypassword123", "john@example.com", "John Doe")
    print("Registration:", result)
    
    # Login user
    result = auth.login_user("john_doe", "mypassword123", "192.168.1.1")
    print("Login:", result)
    
    if result["success"]:
        session_token = result["session_token"]
        
        # Validate session
        validation = auth.validate_session(session_token)
        print("Session validation:", validation)
        
        # Logout
        logout_result = auth.logout_user(session_token)
        print("Logout:", logout_result)