import os
import base64
import tempfile
import mimetypes
import hashlib
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
import threading
import zipfile

class FileManager:
    """Handles file operations, validation, and security"""
    
    def __init__(self, max_file_size=50 * 1024 * 1024):  # 50MB default
        self.max_file_size = max_file_size
        self.allowed_extensions = {
            # Documents
            '.pdf', '.doc', '.docx', '.txt', '.rtf', '.odt',
            # Spreadsheets
            '.xls', '.xlsx', '.csv', '.ods',
            # Presentations
            '.ppt', '.pptx', '.odp',
            # Archives
            '.zip', '.rar', '.7z', '.tar', '.gz',
            # Images (additional to what you already have)
            '.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff', '.svg',
            # Audio (additional)
            '.mp3', '.wav', '.flac', '.aac', '.ogg',
            # Video (additional)
            '.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv',
            # Code files
            '.py', '.js', '.html', '.css', '.cpp', '.c', '.java', '.json', '.xml',
            # Others
            '.epub', '.mobi'
        }
        
        # Files that should not be executed for security
        self.executable_extensions = {
            '.exe', '.bat', '.cmd', '.com', '.scr', '.msi', '.dll',
            '.sh', '.bash', '.ps1', '.vbs', '.jar'
        }
        
        self.temp_download_dir = tempfile.mkdtemp(prefix="chat_downloads_")
        print(f"File download directory: {self.temp_download_dir}")
    
    def validate_file(self, file_path):
        """Validate file before sending"""
        if not os.path.exists(file_path):
            return False, "File does not exist"
        
        file_size = os.path.getsize(file_path)
        if file_size > self.max_file_size:
            return False, f"File size ({file_size / (1024*1024):.1f}MB) exceeds limit ({self.max_file_size / (1024*1024):.1f}MB)"
        
        if file_size == 0:
            return False, "File is empty"
        
        file_extension = Path(file_path).suffix.lower()
        
        # Check for executable files
        if file_extension in self.executable_extensions:
            return False, f"Executable files ({file_extension}) are not allowed for security reasons"
        
        # Check allowed extensions
        if file_extension not in self.allowed_extensions:
            return False, f"File type ({file_extension}) is not allowed"
        
        return True, "File is valid"
    
    def encode_file(self, file_path):
        """Encode file to base64 with metadata"""
        try:
            valid, message = self.validate_file(file_path)
            if not valid:
                return None, None, message
            
            with open(file_path, 'rb') as file:
                file_data = file.read()
            
            # Create file metadata
            file_info = {
                'filename': os.path.basename(file_path),
                'size': len(file_data),
                'mime_type': mimetypes.guess_type(file_path)[0] or 'application/octet-stream',
                'extension': Path(file_path).suffix.lower(),
                'checksum': hashlib.md5(file_data).hexdigest(),
                'timestamp': datetime.now().isoformat()
            }
            
            # Encode file data
            encoded_data = base64.b64encode(file_data).decode('utf-8')
            
            return encoded_data, file_info, "Success"
            
        except Exception as e:
            return None, None, f"Error encoding file: {str(e)}"
    
    def decode_and_save_file(self, encoded_data, file_info, save_directory=None):
        """Decode base64 data and save file"""
        try:
            # Use temp directory if no save directory specified
            if save_directory is None:
                save_directory = self.temp_download_dir
            
            # Ensure save directory exists
            os.makedirs(save_directory, exist_ok=True)
            
            # Decode file data
            file_data = base64.b64decode(encoded_data)
            
            # Verify checksum if available
            if 'checksum' in file_info:
                actual_checksum = hashlib.md5(file_data).hexdigest()
                if actual_checksum != file_info['checksum']:
                    return None, "File corruption detected (checksum mismatch)"
            
            # Create safe filename
            safe_filename = self.sanitize_filename(file_info['filename'])
            file_path = os.path.join(save_directory, safe_filename)
            
            # Handle duplicate filenames
            counter = 1
            original_path = file_path
            while os.path.exists(file_path):
                name, ext = os.path.splitext(original_path)
                file_path = f"{name}_{counter}{ext}"
                counter += 1
            
            # Save file
            with open(file_path, 'wb') as file:
                file.write(file_data)
            
            return file_path, "File saved successfully"
            
        except Exception as e:
            return None, f"Error saving file: {str(e)}"
    
    def sanitize_filename(self, filename):
        """Sanitize filename for security"""
        # Remove path separators and dangerous characters
        dangerous_chars = ['/', '\\', ':', '*', '?', '"', '<', '>', '|']
        for char in dangerous_chars:
            filename = filename.replace(char, '_')
        
        # Limit filename length
        if len(filename) > 255:
            name, ext = os.path.splitext(filename)
            filename = name[:255-len(ext)] + ext
        
        return filename
    
    def get_file_icon(self, file_extension):
        """Get appropriate icon for file type"""
        icon_map = {
            '.pdf': '📄', '.doc': '📝', '.docx': '📝', '.txt': '📄',
            '.xls': '📊', '.xlsx': '📊', '.csv': '📊',
            '.ppt': '📰', '.pptx': '📰',
            '.zip': '🗜️', '.rar': '🗜️', '.7z': '🗜️',
            '.mp3': '🎵', '.wav': '🎵', '.flac': '🎵',
            '.mp4': '🎬', '.avi': '🎬', '.mkv': '🎬',
            '.png': '🖼️', '.jpg': '🖼️', '.jpeg': '🖼️', '.gif': '🖼️',
            '.py': '🐍', '.js': '💛', '.html': '🌐', '.css': '🎨',
            '.epub': '📚', '.mobi': '📚'
        }
        return icon_map.get(file_extension.lower(), '📎')


class FileSharingUI:
    """UI components for file sharing"""
    
    def __init__(self, parent_client):
        self.parent_client = parent_client
        self.file_manager = FileManager()
    
    def add_file_buttons(self, parent_frame):
        """Add file sharing buttons to existing UI"""
        # Public file button
        self.public_file_button = tk.Button(
            parent_frame, 
            text="📎 File", 
            command=self.send_public_file
        )
        self.public_file_button.pack(side='right', padx=(5, 0))
        
        return self.public_file_button
    
    def add_private_file_buttons(self, parent_frame, private_chat_window):
        """Add file sharing buttons to private chat"""
        self.private_file_button = tk.Button(
            parent_frame,
            text="📎 File",
            command=lambda: self.send_private_file(private_chat_window.target_username)
        )
        self.private_file_button.pack(side='right', padx=(5, 0))
        
        return self.private_file_button
    
    def send_public_file(self):
        """Send file to public chat"""
        file_path = filedialog.askopenfilename(
            title="Select File to Send",
            filetypes=[
                ("All Supported", "*.pdf;*.doc;*.docx;*.txt;*.xls;*.xlsx;*.ppt;*.pptx;*.zip;*.rar;*.py;*.js;*.html;*.css;*.json;*.xml"),
                ("Documents", "*.pdf;*.doc;*.docx;*.txt;*.rtf;*.odt"),
                ("Spreadsheets", "*.xls;*.xlsx;*.csv;*.ods"),
                ("Presentations", "*.ppt;*.pptx;*.odp"),
                ("Archives", "*.zip;*.rar;*.7z;*.tar;*.gz"),
                ("Code Files", "*.py;*.js;*.html;*.css;*.cpp;*.c;*.java;*.json;*.xml"),
                ("All Files", "*.*")
            ]
        )
        
        if file_path:
            self.process_and_send_file(file_path, is_private=False)
    
    def send_private_file(self, target_username):
        """Send file to private chat"""
        file_path = filedialog.askopenfilename(
            title=f"Select File to Send to {target_username}",
            filetypes=[
                ("All Supported", "*.pdf;*.doc;*.docx;*.txt;*.xls;*.xlsx;*.ppt;*.pptx;*.zip;*.rar;*.py;*.js;*.html;*.css;*.json;*.xml"),
                ("Documents", "*.pdf;*.doc;*.docx;*.txt;*.rtf;*.odt"),
                ("Spreadsheets", "*.xls;*.xlsx;*.csv;*.ods"),
                ("Presentations", "*.ppt;*.pptx;*.odp"),
                ("Archives", "*.zip;*.rar;*.7z;*.tar;*.gz"),
                ("Code Files", "*.py;*.js;*.html;*.css;*.cpp;*.c;*.java;*.json;*.xml"),
                ("All Files", "*.*")
            ]
        )
        
        if file_path:
            self.process_and_send_file(file_path, is_private=True, target=target_username)
    
    def process_and_send_file(self, file_path, is_private=False, target=None):
        """Process and send file (runs in separate thread to avoid UI blocking)"""
        def send_file_thread():
            try:
                # Show progress
                if hasattr(self.parent_client, 'main_textbox'):
                    self.parent_client.main_textbox.insert(tk.END, "\n📤 Processing file...\n")
                    self.parent_client.main_textbox.see(tk.END)
                    self.parent_client.update()
                
                # Encode file
                encoded_data, file_info, message = self.file_manager.encode_file(file_path)
                
                if not encoded_data:
                    messagebox.showerror("File Error", message)
                    return
                
                # Create file message
                icon = self.file_manager.get_file_icon(file_info['extension'])
                file_size_mb = file_info['size'] / (1024 * 1024)
                
                if is_private and target:
                    file_msg = f"PRIVATEFILE:{target}:{encoded_data}:{file_info['filename']}:{file_info['size']}:{file_info['mime_type']}:{file_info['checksum']}"
                    self.parent_client.send_message(file_msg)
                    
                    # Display in private chat
                    timestamp = datetime.now().strftime('%H:%M:%S')
                    display_text = f"[{timestamp}] You sent file: {icon} {file_info['filename']} ({file_size_mb:.1f}MB)"
                    
                    if target in self.parent_client.private_chat_windows:
                        self.parent_client.private_chat_windows[target].display_file_message(
                            display_text, encoded_data, file_info, "self"
                        )
                else:
                    file_msg = f"FILE:{encoded_data}:{file_info['filename']}:{file_info['size']}:{file_info['mime_type']}:{file_info['checksum']}"
                    self.parent_client.send_message(file_msg)
                    
                    # Display in public chat
                    timestamp = datetime.now().strftime('%H:%M:%S')
                    display_text = f"[{timestamp}] {self.parent_client.current_user['display_name']} sent file: {icon} {file_info['filename']} ({file_size_mb:.1f}MB)"
                    
                    self.parent_client.display_file_message(display_text, encoded_data, file_info, "self")
                
                print(f"File sent successfully: {file_info['filename']}")
                
            except Exception as e:
                error_message = str(e)  # Capture the error message immediately
                print(f"Error in send_file_thread: {error_message}")
                messagebox.showerror("File Send Error", f"Failed to send file: {error_message}")
        
        # Run in separate thread
        threading.Thread(target=send_file_thread, daemon=True).start()
    
    def create_file_display_widget(self, parent, display_text, encoded_data, file_info, sender_type="other"):
        """Create widget to display file message"""
        try:
            # Create frame for file display
            file_frame = tk.Frame(parent)
        
            # File info display
            icon = self.file_manager.get_file_icon(Path(file_info['filename']).suffix)
            file_size_mb = file_info['size'] / (1024 * 1024)
        
            info_text = f"{icon} {file_info['filename']}\n📊 Size: {file_size_mb:.1f}MB"  # Fixed missing opening parenthesis
        
            if sender_type == "self":
                color = "blue"
            else:
                color = "green"
        
            info_label = tk.Label(
                file_frame, 
                text=info_text, 
                fg=color, 
                font=("Arial", 9),
                justify=tk.LEFT,
                wraplength=300
            )
            info_label.pack(anchor='w', padx=5, pady=2)
        
            # Buttons frame
            buttons_frame = tk.Frame(file_frame)
            buttons_frame.pack(fill='x', padx=5, pady=2)
        
            # Download button - define it first so it can be referenced in the nested function
            download_btn = tk.Button(buttons_frame, text="💾 Download", width=12)
        
            # Download function
            def download_file():
                download_btn.config(text="💾 Downloading...", state="disabled", bg="lightblue")
            
                def download_thread():
                    try:
                        print(f"Starting download for: {file_info['filename']}")
                
                        # Let user choose download location
                        save_path = filedialog.asksaveasfilename(
                            title="Save File As",
                            defaultextension=Path(file_info['filename']).suffix,
                            initialfile=file_info['filename'],
                            filetypes=[
                                ("All Files", "*.*"),
                                ("Documents", "*.pdf;*.doc;*.docx;*.txt"),
                                ("Images", "*.png;*.jpg;*.jpeg;*.gif"),
                                ("Archives", "*.zip;*.rar;*.7z")
                            ]
                        )
                
                        if save_path:
                            print(f"User chose save path: {save_path}")
                    
                            # Decode and save file with better error handling
                            try:
                                # Validate base64 data first
                                if not encoded_data:
                                    raise Exception("No encoded data provided")
                            
                                print(f"Encoded data length: {len(encoded_data)}")
                            
                                # Decode base64 data with validation
                                try:
                                    file_data = base64.b64decode(encoded_data, validate=True)
                                except Exception as decode_err:
                                    raise Exception(f"Invalid base64 data: {str(decode_err)}")
                            
                                print(f"Decoded {len(file_data)} bytes")
                        
                                # Verify we have data
                                if len(file_data) == 0:
                                    raise Exception("No file data received after decoding")
                            
                                # Verify checksum if available
                                if 'checksum' in file_info and file_info['checksum']:
                                    actual_checksum = hashlib.md5(file_data).hexdigest()
                                    if actual_checksum != file_info['checksum']:
                                        raise Exception("File corruption detected (checksum mismatch)")
                        
                                # Write file
                                with open(save_path, 'wb') as f:
                                    f.write(file_data)
                        
                                print(f"File saved successfully to: {save_path}")
                        
                                # Update button to success - capture success state
                                def update_success():
                                    try:
                                        download_btn.config(text="✅ Downloaded", bg="lightgreen", state="normal")
                                    except:
                                        pass
                            
                                def show_success():
                                    try:
                                        messagebox.showinfo(
                                            "Download Complete", 
                                            f"File saved successfully!\n\nLocation: {save_path}"
                                    )
                                    except:
                                        pass
                            
                                self.parent_client.after(100, update_success)
                                self.parent_client.after(200, show_success)
                        
                            except Exception as decode_error:
                                decode_error_msg = str(decode_error)  # Capture immediately
                                print(f"Error decoding/saving file: {decode_error_msg}")
                            
                                def update_fail():
                                    try:
                                        download_btn.config(text="❌ Failed", bg="red", state="normal")
                                    except:
                                        pass
                            
                                def show_error():
                                    try:
                                        messagebox.showerror(
                                            "Download Error", 
                                            f"Failed to save file:\n{decode_error_msg}"
                                        )
                                    except:
                                        pass
                            
                                self.parent_client.after(100, update_fail)
                                self.parent_client.after(200, show_error)
                
                        else:
                            print("Download cancelled by user")
                            # Restore button if cancelled
                            def restore_button():
                                try:
                                    download_btn.config(text="💾 Download", bg="SystemButtonFace", state="normal")
                                except:
                                    pass
                        
                            self.parent_client.after(100, restore_button)
                    
                    except Exception as e:
                        main_error_msg = str(e)  # Capture immediately
                        print(f"Error in download thread: {main_error_msg}")
                    
                        def update_error():
                            try:
                                download_btn.config(text="❌ Error", bg="red", state="normal")
                            except:
                                pass
                    
                        def show_main_error():
                            try:
                                messagebox.showerror(
                                    "Download Error", 
                                    f"Download failed:\n{main_error_msg}"
                                )
                            except:
                                pass
                    
                        self.parent_client.after(100, update_error)
                        self.parent_client.after(200, show_main_error)
        
            # Run download in separate thread
                threading.Thread(target=download_thread, daemon=True).start()
    
            # Configure the download button command
            download_btn.config(command=download_file)
            download_btn.pack(side="left", padx=2)
        
            # File details button
            def show_details():
                try:
                    details = f"""File Details:
            
    📁 Name: {file_info['filename']}
   📊 Size: {file_size_mb:.2f} MB ({file_info['size']:,} bytes)
   🏷️ Type: {file_info.get('mime_type', 'Unknown')}
   🔍 Extension: {Path(file_info['filename']).suffix}
   🕒 Timestamp: {file_info.get('timestamp', 'Unknown')}
   #️⃣ Checksum: {file_info.get('checksum', 'N/A')}"""
                
                    messagebox.showinfo("File Details", details)
                except Exception as details_error:
                    messagebox.showerror("Error", f"Could not show file details: {str(details_error)}")
        
            details_btn = tk.Button(
                buttons_frame,
                text="ℹ️ Details",
                command=show_details
            )
            details_btn.pack(side="left", padx=2)
        
            return file_frame
        
        except Exception as e:
            print(f"Error creating file display widget: {e}")
            # Return simple label as fallback
            return tk.Label(parent, text=f"{display_text} [File display error]", fg="red")

# Integration methods for existing Client class
class FileIntegrationMixin:
    """Mixin to add file sharing capabilities to existing Client class"""
    
    def init_file_sharing(self):
        """Initialize file sharing components"""
        if not hasattr(self, 'file_sharing_ui'):
            self.file_sharing_ui = FileSharingUI(self)
    
    def add_file_buttons_to_ui(self):
        """Add file buttons to existing UI (call this in setup_main_ui)"""
        if hasattr(self, 'input_frame'):
            self.file_sharing_ui.add_file_buttons(self.input_frame)
    
    def display_file_message(self, display_text, encoded_data, file_info, sender_type="other"):
        """Display file message in main chat"""
        try:
            self.main_textbox.config(state='normal')
            
            # Add text
            if sender_type == "self":
                self.main_textbox.tag_config("self_file", foreground="blue")
                self.main_textbox.insert(tk.END, f"\n{display_text}\n", "self_file")
            else:
                self.main_textbox.tag_config("other_file", foreground="green")
                self.main_textbox.insert(tk.END, f"\n{display_text}\n", "other_file")
            
            # Add file widget
            file_widget = self.file_sharing_ui.create_file_display_widget(
                self.main_textbox, display_text, encoded_data, file_info, sender_type
            )
            
            self.main_textbox.window_create(tk.END, window=file_widget)
            self.main_textbox.insert(tk.END, "\n\n")
            
            self.main_textbox.config(state='disabled')
            self.main_textbox.see(tk.END)
            
        except Exception as e:
            print(f"Error displaying file message: {e}")
            # Fallback display
            self.main_textbox.insert(tk.END, f"\n{display_text} [File display failed]\n\n")
            self.main_textbox.see(tk.END)
    
    def handle_file_message(self, message):
        """Handle incoming file messages"""
        try:
            if message.startswith("PUBLICFILE:"):
                parts = message.split(':', 6)
                if len(parts) >= 7:
                    sender = parts[1]
                    encoded_data = parts[2]
                    filename = parts[3]
                    file_size = int(parts[4])
                    mime_type = parts[5]
                    checksum = parts[6]
                    
                    file_info = {
                        'filename': filename,
                        'size': file_size,
                        'mime_type': mime_type,
                        'checksum': checksum,
                        'extension': Path(filename).suffix.lower()
                    }
                    
                    timestamp = datetime.now().strftime('%H:%M:%S')
                    icon = self.file_sharing_ui.file_manager.get_file_icon(file_info['extension'])
                    display_text = f"[{timestamp}] {sender} sent file: {icon} {filename} ({file_size/(1024*1024):.1f}MB)"
                    
                    self.display_file_message(display_text, encoded_data, file_info, "other")
            
            elif message.startswith("PRIVATEFILE:"):
                parts = message.split(':', 6)
                if len(parts) >= 7:
                    sender = parts[1]
                    encoded_data = parts[2]
                    filename = parts[3]
                    file_size = int(parts[4])
                    mime_type = parts[5]
                    checksum = parts[6]
                    
                    file_info = {
                        'filename': filename,
                        'size': file_size,
                        'mime_type': mime_type,
                        'checksum': checksum,
                        'extension': Path(filename).suffix.lower()
                    }
                    
                    timestamp = datetime.now().strftime('%H:%M:%S')
                    icon = self.file_sharing_ui.file_manager.get_file_icon(file_info['extension'])
                    display_text = f"[{timestamp}] {sender} sent file: {icon} {filename} ({file_size/(1024*1024):.1f}MB)"
                    
                    # Open private chat window if not open
                    if sender not in self.private_chat_windows:
                        # You'll need to import and create PrivateChatWindow
                        pass  # This will be handled in the integration
                    
                    # Display in private chat
                    if sender in self.private_chat_windows:
                        self.private_chat_windows[sender].display_file_message(
                            display_text, encoded_data, file_info, "other"
                        )
                        self.private_chat_windows[sender].window.lift()
                        
        except Exception as e:
            print(f"Error handling file message: {e}")