import tkinter as tk
from tkinter import ttk, messagebox
import re

class LoginRegistrationWindow:
    def __init__(self, parent_app):
        self.parent_app = parent_app
        self.auth_system = parent_app.auth_system
        
        self.window = tk.Toplevel()
        self.window.title("Chat App - Login/Register")
        self.window.geometry("400x550")
        self.window.resizable(False, False)
        
        # Make it modal
        self.window.transient(parent_app)
        self.window.grab_set()
        
        # Center the window
        self.window.geometry("+%d+%d" % (parent_app.winfo_rootx() + 50, parent_app.winfo_rooty() + 50))
        
        self.create_widgets()
        
        # Handle window close
        self.window.protocol("WM_DELETE_WINDOW", self.on_close)
        
    def create_widgets(self):
        # Main frame
        main_frame = ttk.Frame(self.window, padding="20")
        main_frame.pack(fill='both', expand=True)
        
        # Title
        title_label = ttk.Label(main_frame, text="Welcome to Chat App", font=("Arial", 16, "bold"))
        title_label.pack(pady=(0, 20))
        
        # Notebook for tabs
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill='both', expand=True)
        
        # Login tab
        self.login_frame = ttk.Frame(self.notebook, padding="20")
        self.notebook.add(self.login_frame, text="Login")
        self.create_login_tab()
        
        # Register tab
        self.register_frame = ttk.Frame(self.notebook, padding="20")
        self.notebook.add(self.register_frame, text="Register")
        self.create_register_tab()
    
    def create_login_tab(self):
        # Login form
        ttk.Label(self.login_frame, text="Username:").pack(anchor='w', pady=(0, 5))
        self.login_username = ttk.Entry(self.login_frame, width=30, font=("Arial", 10))
        self.login_username.pack(fill='x', pady=(0, 10))
        
        ttk.Label(self.login_frame, text="Password:").pack(anchor='w', pady=(0, 5))
        self.login_password = ttk.Entry(self.login_frame, width=30, show="*", font=("Arial", 10))
        self.login_password.pack(fill='x', pady=(0, 20))
        
        # Login button
        login_btn = ttk.Button(self.login_frame, text="Login", command=self.login)
        login_btn.pack(fill='x', pady=(0, 10))
        
        # Status label
        self.login_status = ttk.Label(self.login_frame, text="", foreground="red")
        self.login_status.pack(pady=(10, 0))
        
        # Bind Enter key
        self.login_username.bind('<Return>', lambda e: self.login())
        self.login_password.bind('<Return>', lambda e: self.login())
        
        # Focus on username field
        self.login_username.focus()
    
    def create_register_tab(self):
        # Registration form
        ttk.Label(self.register_frame, text="Username:").pack(anchor='w', pady=(0, 5))
        self.reg_username = ttk.Entry(self.register_frame, width=30, font=("Arial", 10))
        self.reg_username.pack(fill='x', pady=(0, 10))
        
        ttk.Label(self.register_frame, text="Email (optional):").pack(anchor='w', pady=(0, 5))
        self.reg_email = ttk.Entry(self.register_frame, width=30, font=("Arial", 10))
        self.reg_email.pack(fill='x', pady=(0, 10))
        
        ttk.Label(self.register_frame, text="Display Name:").pack(anchor='w', pady=(0, 5))
        self.reg_display_name = ttk.Entry(self.register_frame, width=30, font=("Arial", 10))
        self.reg_display_name.pack(fill='x', pady=(0, 10))
        
        ttk.Label(self.register_frame, text="Password:").pack(anchor='w', pady=(0, 5))
        self.reg_password = ttk.Entry(self.register_frame, width=30, show="*", font=("Arial", 10))
        self.reg_password.pack(fill='x', pady=(0, 10))
        
        ttk.Label(self.register_frame, text="Confirm Password:").pack(anchor='w', pady=(0, 5))
        self.reg_confirm_password = ttk.Entry(self.register_frame, width=30, show="*", font=("Arial", 10))
        self.reg_confirm_password.pack(fill='x', pady=(0, 20))
        
        # Register button
        register_btn = ttk.Button(self.register_frame, text="Register", command=self.register)
        register_btn.pack(fill='x', pady=(0, 10))
        
        # Status label
        self.reg_status = ttk.Label(self.register_frame, text="", foreground="red")
        self.reg_status.pack(pady=(10, 0))
        
        # Bind Enter key to register
        self.reg_confirm_password.bind('<Return>', lambda e: self.register())
    
    def validate_email(self, email):
        """Simple email validation"""
        if not email:
            return True  # Email is optional
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return re.match(pattern, email) is not None
    
    def validate_username(self, username):
        """Validate username format"""
        if len(username) < 3:
            return False, "Username must be at least 3 characters long"
        if len(username) > 20:
            return False, "Username must be no more than 20 characters long"
        if not re.match(r'^[a-zA-Z0-9_]+$', username):
            return False, "Username can only contain letters, numbers, and underscores"
        return True, ""
    
    def validate_password(self, password):
        """Validate password strength"""
        if len(password) < 6:
            return False, "Password must be at least 6 characters long"
        if len(password) > 128:
            return False, "Password is too long"
        return True, ""
    
    def login(self):
        username = self.login_username.get().strip()
        password = self.login_password.get()
        
        # Basic validation
        if not username or not password:
            self.login_status.config(text="Please fill in all fields", foreground="red")
            return
        
        # Clear previous status
        self.login_status.config(text="Logging in...", foreground="blue")
        self.window.update()
        
        # Attempt login
        result = self.auth_system.login_user(username, password, "127.0.0.1")
        
        if result["success"]:
            self.login_status.config(text="Login successful!", foreground="green")
            
            # Pass user info to parent app
            self.parent_app.on_login_success({
                'user_id': result['user_id'],
                'username': result['username'],
                'display_name': result['display_name'],
                'session_token': result['session_token']
            })
            
            # Close login window
            self.window.destroy()
        else:
            self.login_status.config(text=result["message"], foreground="red")
    
    def register(self):
        username = self.reg_username.get().strip()
        email = self.reg_email.get().strip()
        display_name = self.reg_display_name.get().strip()
        password = self.reg_password.get()
        confirm_password = self.reg_confirm_password.get()
        
        # Basic validation
        if not username or not password or not display_name:
            self.reg_status.config(text="Please fill in required fields", foreground="red")
            return
        
        # Validate username
        valid, msg = self.validate_username(username)
        if not valid:
            self.reg_status.config(text=msg, foreground="red")
            return
        
        # Validate email if provided
        if email and not self.validate_email(email):
            self.reg_status.config(text="Please enter a valid email address", foreground="red")
            return
        
        # Validate password
        valid, msg = self.validate_password(password)
        if not valid:
            self.reg_status.config(text=msg, foreground="red")
            return
        
        # Check password confirmation
        if password != confirm_password:
            self.reg_status.config(text="Passwords do not match", foreground="red")
            return
        
        # Clear previous status
        self.reg_status.config(text="Creating account...", foreground="blue")
        self.window.update()
        
        # Attempt registration
        result = self.auth_system.register_user(
            username, password, email if email else None, display_name
        )
        
        if result["success"]:
            self.reg_status.config(text="Registration successful! Please login.", foreground="green")
            
            # Switch to login tab and pre-fill username
            self.notebook.select(0)  # Select login tab
            self.login_username.delete(0, 'end')
            self.login_username.insert(0, username)
            self.login_password.focus()
            
            # Clear registration form
            self.reg_username.delete(0, 'end')
            self.reg_email.delete(0, 'end')
            self.reg_display_name.delete(0, 'end')
            self.reg_password.delete(0, 'end')
            self.reg_confirm_password.delete(0, 'end')
        else:
            self.reg_status.config(text=result["message"], foreground="red")
    
    def on_close(self):
        """Handle window close event"""
        # If user closes without logging in, exit the app
        self.parent_app.quit()

class EnhancedClient(tk.Tk):
    """Enhanced client with authentication and chat history"""
    
    def __init__(self):
        super().__init__()
        
        # Initialize authentication and chat history systems
        from UserAuthentication import UserAuthenticationSystem  # You'll need to import this
        from db_manager import ChatHistoryManager    # And this
        
        self.auth_system = UserAuthenticationSystem()
        self.chat_manager = ChatHistoryManager()
        
        # User session info
        self.current_user = None
        self.session_token = None
        
        # Hide main window initially
        self.withdraw()
        
        # Show login/registration window
        self.show_login_window()
    
    def show_login_window(self):
        """Show the login/registration window"""
        self.login_window = LoginRegistrationWindow(self)
    
    def on_login_success(self, user_info):
        """Called when user successfully logs in"""
        self.current_user = user_info
        self.session_token = user_info['session_token']
        
        # Add user to public chat
        self.chat_manager.add_user_to_public_chat(user_info['user_id'])
        
        # Show main application window
        self.deiconify()  # Show main window
        self.setup_main_ui()
        
        # Load chat history
        self.load_chat_history()
    
    def setup_main_ui(self):
        """Setup the main chat UI"""
        self.title(f"Chat App - {self.current_user['display_name']}")
        self.geometry("800x700")
        
        # Your existing UI code goes here...
        # But modify it to not have the simple username entry
        # Instead show the logged-in user's info
        
        # User info frame
        user_info_frame = ttk.Frame(self)
        user_info_frame.pack(fill='x', padx=10, pady=5)
        
        user_label = ttk.Label(user_info_frame, 
                              text=f"Logged in as: {self.current_user['display_name']} (@{self.current_user['username']})",
                              font=("Arial", 10, "bold"))
        user_label.pack(side='left')
        
        logout_btn = ttk.Button(user_info_frame, text="Logout", command=self.logout)
        logout_btn.pack(side='right')
        
        # Rest of your existing UI components...
        # (You'll integrate your existing chat UI here)
    
    def load_chat_history(self):
        """Load and display chat history"""
        # Get user's conversations
        conversations = self.chat_manager.get_user_conversations(self.current_user['user_id'])
        
        # Load public chat history
        public_conv_id = self.chat_manager.get_or_create_public_conversation()
        public_history = self.chat_manager.get_conversation_history(public_conv_id, limit=50)
        
        # Display history in your chat UI
        self.display_history(public_history)
    
    def display_history(self, messages):
        """Display chat history in the UI"""
        for message in messages:
            # Format and display each message
            timestamp = message['sent_at'][:19]  # Remove microseconds
            sender = message['sender_display_name']
            content = message['message_content']
            
            if message['message_type'] == 'text':
                # Display text message
                self.display_text_message(f"[{timestamp}] {sender}: {content}")
            elif message['message_type'] == 'image':
                # Display image message
                self.display_image_message(message)
            elif message['message_type'] == 'audio':
                # Display audio message
                self.display_audio_message(message)
            elif message['message_type'] == 'video':
                # Display video message
                self.display_video_message(message)
    
    def display_text_message(self, text):
        """Display a text message (implement based on your UI)"""
        # This would integrate with your existing main_textbox
        pass
    
    def display_image_message(self, message):
        """Display an image message (implement based on your UI)"""
        pass
    
    def display_audio_message(self, message):
        """Display an audio message (implement based on your UI)"""
        pass
    
    def display_video_message(self, message):
        """Display a video message (implement based on your UI)"""
        pass
    
    def send_message_to_db(self, message_type, content, conversation_id, file_name=None, duration=None):
        """Save message to database"""
        message_id = self.chat_manager.save_message(
            sender_id=self.current_user['user_id'],
            conversation_id=conversation_id,
            message_type=message_type,
            message_content=content,
            file_name=file_name,
            duration=duration
        )
        return message_id
    
    def logout(self):
        """Logout current user"""
        if self.session_token:
            self.auth_system.logout_user(self.session_token)
        
        # Clear user info
        self.current_user = None
        self.session_token = None
        
        # Hide main window and show login again
        self.withdraw()
        self.show_login_window()

# Usage example
if __name__ == "__main__":
    app = EnhancedClient()
    app.mainloop()