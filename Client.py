import threading
import socket
import tkinter as tk
from tkinter import scrolledtext, messagebox
from datetime import datetime
from tkinter import filedialog
from PIL import Image, ImageTk
import base64
import io
import struct
import cv2
import time
from datetime import datetime
from Video_Recorder import VideoRecorder
from Audio_Recorder import AudioRecorder
from UserAuthentication import UserAuthenticationSystem
from db_manager import ChatHistoryManager
from LoginRegistration import LoginRegistrationWindow
from FileManager import FileSharingUI
from pathlib import Path


class PrivateChatWindow:
    def __init__(self, parent_client, target_username):
        self.parent_client = parent_client
        self.target_username = target_username
        
        self.window = tk.Toplevel()
        self.window.title(f"Private Chat with {target_username}")
        self.window.geometry("500x400")
        self.file_sharing_ui = FileSharingUI(self)
        self.audio_recorder = AudioRecorder()
        self.is_recording = False
        self.recording_thread = None

        # Add video recording variables (add after audio recorder initialization)
        self.video_recorder = VideoRecorder()
        self.is_video_recording = False
        self.video_recording_thread = None

        self.chat_area = scrolledtext.ScrolledText(self.window, height=20, width=60, state='disabled')
        self.chat_area.pack(pady=10, padx=10, fill='both', expand=True)
        
        input_frame = tk.Frame(self.window)
        input_frame.pack(pady=5, padx=10, fill='x')
        
        self.input_box = tk.Entry(input_frame, width=50)
        self.input_box.pack(side='left', fill='x', expand=True)
        
        self.send_button = tk.Button(input_frame, text="Send", command=self.send_private_message)
        self.send_button.pack(side='right', padx=(5, 0))

        self.image_button = tk.Button(input_frame, text="Image", command=self.send_private_image)
        self.image_button.pack(side='right', padx=(5, 0))
        
        self.camera_button = tk.Button(input_frame, text="Camera", command=self.take_and_send_private_picture)
        self.camera_button.pack(side='right', padx=(5, 0))

        self.record_button = tk.Button(input_frame, text="🎤 Record", command=self.toggle_recording)
        self.record_button.pack(side='right', padx=(5, 0))

        # Add video button to input frame (add this after the record button)
        self.video_button = tk.Button(input_frame, text="🎥 Video", command=self.toggle_video_recording)
        self.video_button.pack(side='right', padx=(5, 0))
        # Add file button for private chat
        
        # Add file button for private chat
        self.file_button = self.file_sharing_ui.add_file_buttons(input_frame)
        

        self.input_box.bind('<Return>', lambda event: self.send_private_message())
        self.input_box.focus()
        
        self.window.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.window.after(100, self.load_chat_history)

    def load_chat_history(self):
        """Request and load chat history for this private chat"""
        # Request history from server
        history_request = f"GET_PRIVATE_HISTORY:{self.target_username}"
        self.parent_client.send_message(history_request)

    def display_file_message(self, display_text, encoded_data, file_info, sender_type="other"):
        """Display file message in private chat"""
        try:
            self.chat_area.config(state='normal')
        
            if sender_type == "self":
                self.chat_area.tag_config("self_file", foreground="blue")
                self.chat_area.insert(tk.END, display_text + "\n", "self_file")
            else:
                self.chat_area.tag_config("other_file", foreground="green") 
                self.chat_area.insert(tk.END, display_text + "\n", "other_file")
        
            # Create file widget
            file_widget = self.parent_client.file_sharing_ui.create_file_display_widget(
                self.chat_area, display_text, encoded_data, file_info, sender_type
            )
        
            self.chat_area.window_create(tk.END, window=file_widget)
            self.chat_area.insert(tk.END, "\n\n")
        
            self.chat_area.config(state='disabled')
            self.chat_area.see(tk.END)
        
        except Exception as e:
            print(f"Error displaying file message in private chat: {e}")
            self.add_message(f"{display_text} [File display failed]", sender_type)

    def toggle_video_recording(self):
        """Toggle video recording for private chat"""
        if not self.is_video_recording:
            self.start_video_recording()
        else:
            self.stop_video_recording()

    def start_video_recording(self):
        """Start private video recording"""
        try:
            print("Starting private video recording...")
        
            # Make sure previous recording is stopped
            if self.is_video_recording:
                print("Already recording, stopping first...")
                self.stop_video_recording()
                return
        
            # Reset video recorder
            self.video_recorder = VideoRecorder()
        
            # Start recording
            self.video_recorder.start_recording()
            self.is_video_recording = True
        
            # Better visual feedback
            self.video_button.config(
                text="🔴 RECORDING VIDEO...", 
                bg="red", 
                fg="white",
                font=("Arial", 10, "bold")
            )
        
            # Add status to window title
            original_title = self.window.title()
            if "🎥 RECORDING" not in original_title:
                self.window.title(f"🎥 RECORDING - {original_title}")
        
            # Start recording thread
            self.video_recording_thread = threading.Thread(target=self.private_video_recording_loop)
            self.video_recording_thread.daemon = True
            self.video_recording_thread.start()
        
            print("Private video recording started...")
        
        except Exception as e:
            messagebox.showerror("Error", f"Could not start video recording: {str(e)}") 


    def private_video_recording_loop(self):
        """Private video recording loop with live preview"""
        preview_window_name = f"Private Video to {self.target_username} - ESC to stop, SPACE to send"
    
        try:
            cv2.namedWindow(preview_window_name, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(preview_window_name, 640, 480)
        
            while self.is_video_recording:
                success, frame = self.video_recorder.record_frame()
            
                if not success or frame is None:
                    break
            
                # Show live preview
                display_frame = frame.copy()
            
                # Add recording indicator
                cv2.circle(display_frame, (30, 30), 15, (0, 0, 255), -1)  # Red circle
                cv2.putText(display_frame, "REC", (10, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            
                 # Add timer
                elapsed = time.time() - self.video_recorder.start_time if self.video_recorder.start_time else 0
                timer_text = f"{elapsed:.1f}s / 30s"
                cv2.putText(display_frame, timer_text, (10, 470), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
                 # Add recipient info
                recipient_text = f"To: {self.target_username}"
                cv2.putText(display_frame, recipient_text, (10, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
            
                cv2.imshow(preview_window_name, display_frame)
            
                # Check for key presses
                key = cv2.waitKey(1) & 0xFF
                if key == 27:  # ESC - stop without sending
                    print("ESC pressed - canceling private video")
                    self.is_video_recording = False
                    self.window.after(100, self.cancel_video_recording)
                    break
                elif key == 32:  # SPACE - stop and send
                    print("SPACE pressed - sending private video")
                    self.is_video_recording = False
                    self.window.after(100, self.complete_video_recording)
                    break
            
                # Auto-stop at max duration
                if elapsed >= self.video_recorder.max_duration:
                    print("Max duration reached - auto-stopping private video")
                    self.is_video_recording = False
                    self.window.after(100, self.complete_video_recording)
                    break
            
                time.sleep(0.05)  # ~20 FPS
    
        except Exception as e:
            print(f"Error in private video recording loop: {e}")
            self.window.after(100, self.reset_video_ui)
    
        finally:
            cv2.destroyWindow(preview_window_name)
             
    def complete_video_recording(self):
        """Complete private video recording and send"""
        try:
            print("Completing private video recording...")
        
            # Wait for recording thread to finish
            if self.video_recording_thread and self.video_recording_thread.is_alive():
                self.video_recording_thread.join(timeout=3.0)
        
            # Reset UI first
            self.reset_video_ui()
        
            # Stop recording and get video data
            video_data, filename, duration = self.video_recorder.stop_recording()
        
            if video_data and filename and duration:
                try:
                    # Send private video message
                    private_video_msg = f"PRIVATEVIDEO:{self.target_username}:{video_data}:{filename}:{duration}"
                    self.parent_client.send_message(private_video_msg)
                
                    timestamp = datetime.now().strftime('%H:%M:%S')
                    self.display_private_video(f"[{timestamp}] You sent video: {filename} ({duration})", video_data, "self")
                
                    print(f"Private video sent successfully: {filename}")
                
                except Exception as e:
                    print(f"Send error: {e}")
                    messagebox.showerror("Error", f"Failed to send video: {str(e)}")
            else:
                print("No valid video data received")
                messagebox.showwarning("Warning", "No video was recorded or processing failed")
            
        except Exception as e:
            print(f"Error completing private video recording: {e}")
            messagebox.showerror("Error", f"Private video recording failed: {str(e)}")
            self.reset_video_ui()

    def cancel_video_recording(self):
        """Cancel private video recording without sending"""
        print("Canceling private video recording...")
    
        self.is_video_recording = False
    
        if self.video_recording_thread and self.video_recording_thread.is_alive():
            self.video_recording_thread.join(timeout=2.0)
    
        # Cleanup video recorder
        self.video_recorder.cleanup()
    
        self.reset_video_ui()
        print("Private video recording canceled")

    def stop_video_recording(self):
        """Stop video recording (called by button)"""
        if self.is_video_recording:
            self.complete_video_recording()

    def reset_video_ui(self):
        """Reset private video recording UI elements"""
        self.video_button.config(
            text="🎥 Video", 
            bg="SystemButtonFace",
            fg="black",
            font=("Arial", 9, "normal")
        )
    
        # Restore window title
        title = self.window.title()
        if "🎥 RECORDING - " in title:
            self.window.title(title.replace("🎥 RECORDING - ", ""))

    def display_private_video(self, prefix_text, video_data, sender_type="other"):
        """Display video message in private chat"""
        self.chat_area.config(state='normal')
    
        if sender_type == "self":
            self.chat_area.tag_config("self_msg", foreground="blue")
            self.chat_area.insert(tk.END, prefix_text + "\n", "self_msg")
        else:
            self.chat_area.tag_config("other_msg", foreground="green")
            self.chat_area.insert(tk.END, prefix_text + "\n", "other_msg")
    
            # Create enhanced play button with feedback
        button_frame = tk.Frame(self.chat_area)
    
        def play_video_with_feedback():
            play_btn.config(text="🎬 Playing...", bg="lightgreen", state="disabled")
        
            def play_thread():
                try:
                    print(f"Playing private video: {len(video_data)} bytes")
                    self.parent_client.video_recorder.play_video_from_base64(video_data)
                    # Use after() to safely update GUI from thread
                    self.window.after(100, lambda: play_btn.config(text="▶️ Play Video", bg="SystemButtonFace", state="normal"))
                except Exception as e:
                    print(f"Error playing private video: {e}")
                    self.window.after(100, lambda: play_btn.config(text="❌ Error", bg="red", state="normal"))
        
            threading.Thread(target=play_thread, daemon=True).start()
    
        play_btn = tk.Button(button_frame, text="▶️ Play Video", command=play_video_with_feedback)
        play_btn.pack(side="left", padx=5)
    
        # Add debug info
        debug_label = tk.Label(button_frame, text=f"({len(video_data)} bytes)", fg="gray", font=("Arial", 8))
        debug_label.pack(side="left", padx=5)
    
        self.chat_area.window_create(tk.END, window=button_frame)
        self.chat_area.insert(tk.END, "\n\n")
    
        self.chat_area.config(state='disabled')
        self.chat_area.see(tk.END)



    def toggle_recording(self):
        if not self.is_recording:
            self.start_recording()
        else:
            self.stop_recording()

    def start_recording(self):
        try:
            self.audio_recorder.start_recording()
            self.is_recording = True
        
        # Better visual feedback
            self.record_button.config(
                text="🔴 RECORDING...", 
                bg="red", 
                fg="white",
                font=("Arial", 10, "bold")
            )
        
            # Add status to window title
            original_title = self.window.title()
            if "🎤 RECORDING" not in original_title:
                self.window.title(f"🎤 RECORDING - {original_title}")
        
            self.recording_thread = threading.Thread(target=self.recording_loop)
            self.recording_thread.daemon = True
            self.recording_thread.start()
        
            print("Private recording started...")  # Debug print
        
        except Exception as e:
            messagebox.showerror("Error", f"Could not start recording: {str(e)}")

    def recording_loop(self):
        while self.is_recording:
            if not self.audio_recorder.record_chunk():
                break
            threading.Event().wait(0.1)  # Small delay

    def stop_recording(self):
        if self.is_recording:
            print("Stopping private recording...")  # Debug print
        
            self.is_recording = False
            self.record_button.config(
                text="🎤 Record", 
                bg="SystemButtonFace",
                fg="black",
                font=("Arial", 9, "normal")
            )
        
            # Restore window title
            title = self.window.title()
            if "🎤 RECORDING - " in title:
                self.window.title(title.replace("🎤 RECORDING - ", ""))
        
            audio_data, filename, duration = self.audio_recorder.stop_recording()
        
            if audio_data:
                try:
                    private_audio_msg = f"PRIVATEAUDIO:{self.target_username}:{audio_data}:{filename}:{duration}"
                    self.parent_client.send_message(private_audio_msg)
            
                    timestamp = datetime.now().strftime('%H:%M:%S')
                    self.display_private_audio(f"[{timestamp}] You sent audio: {filename} ({duration})", audio_data, "self")
            
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to send audio: {str(e)}")

    def display_private_audio(self, prefix_text, audio_data, sender_type="other"):
        self.chat_area.config(state='normal')
    
        if sender_type == "self":
            self.chat_area.tag_config("self_msg", foreground="blue")
            self.chat_area.insert(tk.END, prefix_text + "\n", "self_msg")
        else:
            self.chat_area.tag_config("other_msg", foreground="green")
            self.chat_area.insert(tk.END, prefix_text + "\n", "other_msg")
    
        # Create enhanced play button with feedback
        button_frame = tk.Frame(self.chat_area)
    
        def play_audio_with_feedback():
            play_btn.config(text="🔊 Playing...", bg="lightgreen", state="disabled")
        
            def play_thread():
                try:
                    print(f"Playing private audio: {len(audio_data)} bytes")
                    self.audio_recorder.play_audio_from_base64(audio_data)
                    # Use after() to safely update GUI from thread
                    self.window.after(100, lambda: play_btn.config(text="▶️ Play", bg="SystemButtonFace", state="normal"))
                except Exception as e:
                    print(f"Error playing private audio: {e}")
                    self.window.after(100, lambda: play_btn.config(text="▶️ Play", bg="SystemButtonFace", state="normal"))
        
            threading.Thread(target=play_thread, daemon=True).start()
    
        play_btn = tk.Button(button_frame, text="▶️ Play", command=play_audio_with_feedback)
        play_btn.pack(side="left", padx=5)
    
       # Add debug info
        debug_label = tk.Label(button_frame, text=f"({len(audio_data)} bytes)", fg="gray", font=("Arial", 8))
        debug_label.pack(side="left", padx=5)
    
        self.chat_area.window_create(tk.END, window=button_frame)
        self.chat_area.insert(tk.END, "\n\n")
    
        self.chat_area.config(state='disabled')
        self.chat_area.see(tk.END)

    def play_audio(self, audio_data):
         def play_with_feedback():
             try:
                 # Find and update the button
                 for widget in self.chat_area.winfo_children():
                     if isinstance(widget, tk.Button) and widget['text'] == "▶️ Play":
                         widget.config(text="🔊 Playing...", bg="lightgreen", state="disabled")
                         self.chat_area.update()
                         break
            
                 print("Playing private audio...")
                 self.audio_recorder.play_audio_from_base64(audio_data)
            
                 # Restore button
                 for widget in self.chat_area.winfo_children():
                     if isinstance(widget, tk.Button) and widget['text'] == "🔊 Playing...":
                         widget.config(text="▶️ Play", bg="SystemButtonFace", state="normal")
                         break
                    
             except Exception as e:
                 print(f"Error playing private audio: {e}")
                 # Restore button on error
                 for widget in self.chat_area.winfo_children():
                     if isinstance(widget, tk.Button) and widget['text'] == "🔊 Playing...":
                         widget.config(text="▶️ Play", bg="SystemButtonFace", state="normal")
                         break
    
         threading.Thread(target=play_with_feedback, daemon=True).start()

    def send_private_message(self):
        message = self.input_box.get().strip()
        if not message:
            return
            
        self.input_box.delete(0, 'end')
        
        if self.ephemeral_var.get():
            expire_seconds = self.expire_time.get()
            private_msg = f"EPHEMERAL_PRIVATE:{self.target_username}:{expire_seconds}:{message}"
            display_prefix = f"🕐{expire_seconds}s"
        else:
            private_msg = f"PRIVATE:{self.target_username}:{message}"
            display_prefix = ""
        self.parent_client.send_message(private_msg)
        
        timestamp = datetime.now().strftime('%H:%M:%S')
        self.add_message(f"[{timestamp}] You {display_prefix}: {message}", "self")
        
    def add_message(self, message, sender_type="other"):
        self.chat_area.config(state='normal')
        
        if sender_type == "self":
            self.chat_area.tag_config("self_msg", foreground="blue")
            self.chat_area.insert(tk.END, message + "\n", "self_msg")
        else:
            self.chat_area.tag_config("other_msg", foreground="green")
            self.chat_area.insert(tk.END, message + "\n", "other_msg")
            
        self.chat_area.config(state='disabled')
        self.chat_area.see(tk.END)
        
    def on_closing(self):
        # Find the chat key for this window
        current_username = self.parent_client.current_user['username']
        chat_participants = sorted([current_username, self.target_username])
        chat_key = f"{chat_participants[0]}_{chat_participants[1]}"
    
        if chat_key in self.parent_client.private_chat_windows:
            del self.parent_client.private_chat_windows[chat_key]
        self.window.destroy()

    def send_private_image(self):
        file_path = filedialog.askopenfilename(
            title="Select Image",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.gif *.bmp")]
        )

        if file_path:
            try:
                with Image.open(file_path) as img:
                    img.thumbnail((800, 600), Image.Resampling.LANCZOS)
                
                    buffer = io.BytesIO()
                    img.save(buffer, format='JPEG')
                    image_data = base64.b64encode(buffer.getvalue()).decode('utf-8')
                
                    filename = file_path.split('/')[-1]
                
                    private_img_msg = f"PRIVATEIMAGE:{self.target_username}:{image_data}:{filename}"
                    self.parent_client.send_message(private_img_msg)
                
                    timestamp = datetime.now().strftime('%H:%M:%S')
                    self.display_private_image(f"[{timestamp}] You sent image: {filename}", image_data, "self")
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to send image: {str(e)}")

    def display_private_image(self, prefix_text, image_data, sender_type="other"):
        try:
            self.chat_area.config(state='normal')
        
            if sender_type == "self":
                self.chat_area.tag_config("self_msg", foreground="blue")
                self.chat_area.insert(tk.END, prefix_text + "\n", "self_msg")
            else:
                self.chat_area.tag_config("other_msg", foreground="green")
                self.chat_area.insert(tk.END, prefix_text + "\n", "other_msg")
        
            image_bytes = base64.b64decode(image_data)
            image = Image.open(io.BytesIO(image_bytes))
            image.thumbnail((250, 250), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(image)
        
            self.chat_area.image_create(tk.END, image=photo)
            self.chat_area.insert(tk.END, "\n\n")
        
            if not hasattr(self.chat_area, 'images'):
                self.chat_area.images = []
            self.chat_area.images.append(photo)
        
            self.chat_area.config(state='disabled')
            self.chat_area.see(tk.END)
        
        except Exception as e:
            self.add_message(f"{prefix_text} [Image failed to display]", sender_type)

    def take_and_send_private_picture(self):
        """Take picture with camera and send to private chat"""
        image_data, filename = self.parent_client.capture_image_from_camera()
    
        if image_data and filename:
            try:
                # Send using existing private image protocol
                private_img_msg = f"PRIVATEIMAGE:{self.target_username}:{image_data}:{filename}"
                self.parent_client.send_message(private_img_msg)
            
                timestamp = datetime.now().strftime('%H:%M:%S')
                self.display_private_image(f"[{timestamp}] You sent image: {filename}", image_data, "self")
            
            except Exception as e:
                messagebox.showerror("Error", f"Failed to send camera image: {str(e)}")


        
class Client(tk.Tk):
    def __init__(self):
        self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.host = '192.168.56.1'
        self.port = 12345
        self.connected_users = []
        self.private_chat_windows = {}
        super().__init__()
        #self.geometry("800x700")
         # Initialize systems
        self.auth_system = UserAuthenticationSystem()
        self.chat_manager = ChatHistoryManager()
        
        # User session info
        self.current_user = None
        self.session_token = None
        self.file_sharing_ui = None
        # Hide main window initially
        #self.withdraw()
        
        # Show login window first
        self.show_login_window()
        
        

    def show_login_window(self):
        self.login_window = LoginRegistrationWindow(self)
    
    def on_login_success(self, user_info):
        self.current_user = user_info
        self.session_token = user_info['session_token']
        
        # Show main window
        self.deiconify()
        self.setup_main_ui()
        
        # Connect to server with session token
        self.connect_to_server()

    def setup_main_ui(self):
        # Move your existing UI setup code here
        self.geometry("800x700")
        self.title(f"Chat App - {self.current_user['display_name']}")
        self.file_sharing_ui = FileSharingUI(self)
        # User info frame with logout button
        user_info_frame = tk.Frame(self)
        user_info_frame.pack(fill='x', padx=10, pady=5)
        
        user_label = tk.Label(user_info_frame, 
                              text=f"Logged in as: {self.current_user['display_name']} (@{self.current_user['username']})",
                              font=("Arial", 10, "bold"))
        user_label.pack(side='left')
        
        logout_btn = tk.Button(user_info_frame, text="Logout", command=self.logout)
        logout_btn.pack(side='right')
        # Connection frame
        connection_frame = tk.Frame(self)
        connection_frame.pack(fill='x', padx=10, pady=5)
        
        self.name_label = tk.Label(connection_frame, text="Name:")
        self.name_label.pack(side='left')
        self.name_text = tk.Entry(connection_frame, width=20)
        self.name_text.pack(side='left', padx=5)
        self.connect_button = tk.Button(connection_frame, text="Connect", command=self.connect_to_server)
        self.connect_button.pack(side='left', padx=5)
        
        # Users list frame
        users_frame = tk.LabelFrame(self, text="All Users (🟢 Online • ⚫ Offline)")
        users_frame.pack(fill='x', padx=10, pady=5)
        
        users_control_frame = tk.Frame(users_frame)
        users_control_frame.pack(fill='x', padx=5, pady=5)
        
        self.refresh_button = tk.Button(users_control_frame, text="Refresh Users", command=self.refresh_user_status, state='normal')
        self.refresh_button.pack(side='right')

        # NEW: Add status filter buttons
        filter_frame = tk.Frame(users_control_frame)
        filter_frame.pack(side='left')
        
        tk.Label(filter_frame, text="Show:").pack(side='left')
        self.show_all_btn = tk.Button(filter_frame, text="All", command=lambda: self.filter_users('all'))
        self.show_all_btn.pack(side='left', padx=2)
        
        self.show_online_btn = tk.Button(filter_frame, text="Online Only", command=lambda: self.filter_users('online'))
        self.show_online_btn.pack(side='left', padx=2)
        
        # Users listbox with scrollbar
        listbox_frame = tk.Frame(users_frame)
        listbox_frame.pack(fill='x', padx=5, pady=5)


        self.users_listbox = tk.Listbox(users_frame, height=6)
        scrollbar = tk.Scrollbar(listbox_frame, orient="vertical")
        self.users_listbox.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.users_listbox.yview)


        self.users_listbox.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.users_listbox.bind('<Double-Button-1>', self.open_private_chat)
        
        # NEW: Store user status data
        self.all_users_status = []
        self.current_filter = 'all'
        # Main chat area (public chat)
        chat_frame = tk.LabelFrame(self, text="Public Chat")
        chat_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        self.main_textbox = scrolledtext.ScrolledText(chat_frame, height=20, width=80)
        self.main_textbox.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Input area for public messages
        input_frame = tk.Frame(chat_frame)
        input_frame.pack(fill='x', padx=5, pady=5)
        
        self.input_box = tk.Entry(input_frame)
        self.input_box.pack(side='left', fill='x', expand=True)
        self.send_button = tk.Button(input_frame, text="Send Public", command=self.send_to_server)
        self.send_button.pack(side='right', padx=(5, 0))

        self.image_button = tk.Button(input_frame, text="Image", command=self.send_public_image)
        self.image_button.pack(side='right', padx=(5, 0))

        self.image_button = tk.Button(input_frame, text="Camera", command=self.take_and_send_public_picture)
        self.image_button.pack(side='right', padx=(5, 0))
        self.record_button = tk.Button(input_frame, text="🎤 Record", command=self.toggle_public_recording)
        self.record_button.pack(side='right', padx=(5, 0))

        # Add video button to input frame (add this after the record button)
        self.video_button = tk.Button(input_frame, text="🎥 Video", command=self.toggle_public_video_recording)
        self.video_button.pack(side='right', padx=(5, 0))

        # NOW it's safe to add file buttons
        self.file_button = self.file_sharing_ui.add_file_buttons(input_frame)
        # Add to the end of __init__
        self.audio_recorder = AudioRecorder()
        self.is_recording = False
        self.recording_thread = None
         # Add video recorder (add this after audio_recorder initialization)
        self.video_recorder = VideoRecorder()
        self.is_video_recording = False
        self.video_recording_thread = None
        self.video_preview_window = None
        self.input_box.bind('<Return>', lambda event: self.send_to_server())
        ephemeral_frame = tk.Frame(input_frame)
        ephemeral_frame.pack(side='right', padx=(5, 0))

        self.ephemeral_var = tk.BooleanVar(value=False)
        self.ephemeral_check = tk.Checkbutton(
            ephemeral_frame, 
            text="Disappear", 
            variable=self.ephemeral_var
        )
        self.ephemeral_check.pack(side='left')

        self.expire_time = tk.StringVar(value="30")
        self.expire_dropdown = tk.OptionMenu(
            ephemeral_frame,
            self.expire_time,
            "10", "30", "60", "300"  # seconds
        )
        self.expire_dropdown.pack(side='left')
        tk.Label(ephemeral_frame, text="sec").pack(side='left')
    def refresh_user_status(self):
        """Request updated user status from server"""
        self.send_message("GETUSERSTATUS")

    def filter_users(self, filter_type):
        """Filter users by online/offline status"""
        self.current_filter = filter_type
        self.update_user_status_display()

    def update_user_status_display(self):
        """Update the users listbox based on current filter"""
        self.users_listbox.delete(0, tk.END)
        
        current_username = self.current_user['username'] if self.current_user else ""
        
        for user_data in self.all_users_status:
            # Don't show current user in the list
            if user_data['username'] == current_username:
                continue
            
            # Apply filter
            if self.current_filter == 'online' and user_data['status'] != 'online':
                continue
            
            # Format display text
            display_text = f"{user_data['indicator']} {user_data['display_name']}"
            if user_data['status'] == 'online':
                display_text += " (Online)"
            #else:
                #display_text += f" (Last seen: {self.format_last_seen(user_data['last_seen'])})"
            
            self.users_listbox.insert(tk.END, display_text)
            
            # Store original username for private chat
            index = self.users_listbox.size() - 1
            if not hasattr(self.users_listbox, 'user_mapping'):
                self.users_listbox.user_mapping = {}
            self.users_listbox.user_mapping[index] = user_data['username']

    
    def display_file_message(self, display_text, encoded_data, file_info, sender_type="other"):
        """Display file message in main chat"""
        try:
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
            self.main_textbox.see(tk.END)
        
        except Exception as e:
            print(f"Error displaying file message: {e}")
            self.main_textbox.insert(tk.END, f"\n{display_text} [File display failed]\n\n")
            self.main_textbox.see(tk.END)

    def logout(self):
        """Logout current user properly"""
        try:
            # Send logout message to server if connected
            if hasattr(self, 'client_socket') and self.client_socket:
                try:
                    self.send_message("LOGOUT")
                except:
                    pass  # Server might already be disconnected
                
                # Close socket
                try:
                    self.client_socket.close()
                except:
                    pass
            
            # Logout from authentication system
            if self.session_token:
                self.auth_system.logout_user(self.session_token)
            
            # Clear user info
            self.current_user = None
            self.session_token = None
            
            # Close all private chat windows
            for chat_key, window in list(self.private_chat_windows.values()):
                try:
                    window.window.destroy()
                except:
                    pass
            self.private_chat_windows.clear()
            
            # Clear the main window
            for widget in self.winfo_children():
                widget.destroy()
            
            # Hide main window and show login again
            self.withdraw()
            self.show_login_window()
            
        except Exception as e:
            print(f"Error during logout: {e}")
            # Force close application if logout fails
            self.quit()

    def on_closing(self):
        """Handle window close event properly"""
        try:
            # Perform proper logout
            self.logout()
        except:
            # If logout fails, force quit
            self.quit()
    def toggle_public_video_recording(self):
        if not self.is_video_recording:
            self.start_public_video_recording()
        else:
            self.stop_public_video_recording()

    def start_public_video_recording(self):
        """Start public video recording"""
        try:
            print("Attempting to start video recording...")
        
            # Make sure previous recording is stopped
            if self.is_video_recording:
                print("Already recording, stopping first...")
                self.stop_public_video_recording()
                return
        
            # Reset video recorder
            self.video_recorder = VideoRecorder()
        
            # Start recording
            self.video_recorder.start_recording()
            self.is_video_recording = True
        
            # Update UI
            self.video_button.config(
                text="🔴 RECORDING VIDEO...", 
                bg="red", 
                fg="white",
                font=("Arial", 10, "bold")
            )
        
            # Add status label if it doesn't exist
            if not hasattr(self, 'video_recording_status'):
                self.video_recording_status = tk.Label(self, text="", fg="red", font=("Arial", 10, "bold"))
                self.video_recording_status.pack()
        
            self.video_recording_status.config(text="🎥 Recording video... (Max 30s)")
        
            # Start recording thread
            self.video_recording_thread = threading.Thread(target=self.public_video_recording_loop)
            self.video_recording_thread.daemon = True
            self.video_recording_thread.start()
        
            print("Video recording started successfully")
        
        except Exception as e:
            print(f"Failed to start video recording: {e}")
            messagebox.showerror("Error", f"Could not start video recording: {str(e)}")
            self.reset_video_ui()

    def public_video_recording_loop(self):
        """Video recording loop with live preview"""
        preview_window_name = "Video Recording - Press ESC to stop, SPACE to stop and send"
    
        try:
            cv2.namedWindow(preview_window_name, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(preview_window_name, 640, 480)
        
            while self.is_video_recording:
                success, frame = self.video_recorder.record_frame()
            
                if not success or frame is None:
                    break
            
                # Show live preview
                display_frame = frame.copy()
            
                # Add recording indicator
                cv2.circle(display_frame, (30, 30), 15, (0, 0, 255), -1)  # Red circle
                cv2.putText(display_frame, "REC", (10, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2)
            
                # Add timer
                elapsed = time.time() - self.video_recorder.start_time if self.video_recorder.start_time else 0
                timer_text = f"{elapsed:.1f}s / 30s"
                cv2.putText(display_frame, timer_text, (10, 470), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            
                cv2.imshow(preview_window_name, display_frame)
            
                # Check for key presses
                key = cv2.waitKey(1) & 0xFF
                if key == 27:  # Esc stopping without sending
                    print("ESC pressed - stopping without sending")
                    self.is_video_recording = False
                    self.after(100, self.cancel_video_recording)
                    break
                elif key == 32:  # SPACE - stop and send
                    print("SPACE pressed - stopping and sending")
                    self.is_video_recording = False
                    self.after(100, self.complete_video_recording)
                    break
            
                # Auto-stop at max duration
                if elapsed >= self.video_recorder.max_duration:
                    print("Max duration reached - auto-stopping")
                    self.is_video_recording = False
                    self.after(100, self.complete_video_recording)
                    break
            
                time.sleep(0.05)  # ~20 FPS
    
        except Exception as e:
            print(f"Error in video recording loop: {e}")
            self.after(100, self.reset_video_ui)
    
        finally:
            cv2.destroyWindow(preview_window_name)

    def complete_video_recording(self):
        """Complete video recording and send"""
        try:
            print("Completing video recording...")
        
            if hasattr(self, 'video_recording_status'):
                self.video_recording_status.config(text="Processing video...")
        
             # Wait for recording thread to finish
            if self.video_recording_thread and self.video_recording_thread.is_alive():
                self.video_recording_thread.join(timeout=3.0)
        
            # Stop recording and get video data
            video_data, filename, duration = self.video_recorder.stop_recording()
        
            self.reset_video_ui()
        
            if video_data and filename and duration:
                try:
                    # Send video message
                    video_msg = f"VIDEO:{video_data}:{filename}:{duration}"
                    print(f"Sending video message: {len(video_msg)} chars")
                    self.send_message(video_msg)
                
                    timestamp = datetime.now().strftime('%H:%M:%S')
                    # Display immediately for self
                    self.after(100, lambda: self.display_public_video(
                        f"[{timestamp}] {self.name_text.get()} sent video: {filename} ({duration})", 
                        video_data, 
                        "self"
                    ))
                
                    print(f"Video sent successfully: {filename}")
                
                except Exception as e:
                    print(f"Send error: {e}")
                    messagebox.showerror("Error", f"Failed to send video: {str(e)}")
            else:
                print("No valid video data received")
                messagebox.showwarning("Warning", "No video was recorded or processing failed")
            
        except Exception as e:
            print(f"Error completing video recording: {e}")
            messagebox.showerror("Error", f"Video recording failed: {str(e)}")
            self.reset_video_ui()

    def cancel_video_recording(self):
        """Cancel video recording without sending"""
        print("Canceling video recording...")
    
        self.is_video_recording = False
    
        if self.video_recording_thread and self.video_recording_thread.is_alive():
            self.video_recording_thread.join(timeout=2.0)
    
        # Cleanup video recorder
        self.video_recorder.cleanup()
    
        self.reset_video_ui()
        print("Video recording canceled")

    def stop_public_video_recording(self):
        """Stop video recording (called by button)"""
        if self.is_video_recording:
            self.complete_video_recording()

    def reset_video_ui(self):
        """Reset video recording UI elements"""
        self.video_button.config(
            text="🎥 Video", 
            bg="SystemButtonFace",
            fg="black",
            font=("Arial", 9, "normal")
        )
    
        if hasattr(self, 'video_recording_status'):
            self.video_recording_status.config(text="")

    def display_public_video(self, prefix_text, video_data, sender_type="other"):
        """Display video message in public chat"""
        try:
            print(f"Displaying video: {prefix_text}, data_length={len(video_data)}, sender_type={sender_type}")
        
            if sender_type == "self":
                self.main_textbox.tag_config("self_video", foreground="blue")
                self.main_textbox.insert(tk.END, f"\n{prefix_text}\n", "self_video")
            else:
                self.main_textbox.insert(tk.END, f"\n{prefix_text}\n")
        
            # Create button frame
            button_frame = tk.Frame(self.main_textbox)
        
            def play_video_with_feedback():
                play_btn.config(text="🎬 Playing...", bg="lightgreen", state="disabled")
            
                def play_thread():
                    try:
                        print(f"Playing video: {len(video_data)} bytes")
                        self.video_recorder.play_video_from_base64(video_data)
                        # Use after() for thread-safe GUI update
                        self.after(100, lambda: play_btn.config(text="▶️ Play Video", bg="SystemButtonFace", state="normal"))
                    except Exception as e:
                        print(f"Error playing video: {e}")
                        self.after(100, lambda: play_btn.config(text="❌ Error", bg="red", state="normal"))
            
                threading.Thread(target=play_thread, daemon=True).start()
        
            play_btn = tk.Button(button_frame, text="▶️ Play Video", command=play_video_with_feedback)
            play_btn.pack(side="left", padx=5)
        
            # Add debug info
            debug_label = tk.Label(button_frame, text=f"({len(video_data)} bytes)", fg="gray", font=("Arial", 8))
            debug_label.pack(side="left", padx=5)
        
            self.main_textbox.window_create(tk.END, window=button_frame)
            self.main_textbox.insert(tk.END, "\n\n")
            self.main_textbox.see(tk.END)
        
            print("Video display completed successfully")
        
        except Exception as e:
            print(f"Error displaying video: {e}")
            import traceback
            traceback.print_exc()
        
            # Fallback display
            self.main_textbox.insert(tk.END, f"\n{prefix_text} [Video display failed]\n\n")
            self.main_textbox.see(tk.END)

    def toggle_public_recording(self):
        if not self.is_recording:
            self.start_public_recording()
        else:
            self.stop_public_recording()

    def start_public_recording(self):
        try:
            print("Attempting to start recording...")
            # Make sure previous recording is stopped
            if self.is_recording:
                print("Already recording, stopping first...")
                self.stop_public_recording()
                return
        
            # Reset recorder
            self.audio_recorder = AudioRecorder()
        
            self.audio_recorder.start_recording()
            self.is_recording = True
        
            # Update UI
            self.record_button.config(
                text="🔴 RECORDING...", 
                bg="red", 
                fg="white",
                font=("Arial", 10, "bold")
            )
        
            # Add status label if it doesn't exist
            if not hasattr(self, 'recording_status'):
                self.recording_status = tk.Label(self, text="", fg="red", font=("Arial", 10, "bold"))
                self.recording_status.pack()
        
            self.recording_status.config(text="🎤 Recording audio...")
        
            # Start recording thread
            self.recording_thread = threading.Thread(target=self.public_recording_loop)
            self.recording_thread.daemon = True
            self.recording_thread.start()
        
            print("Recording started successfully")
        
        except Exception as e:
            print(f"Failed to start recording: {e}")
            import traceback
            traceback.print_exc()
            messagebox.showerror("Error", f"Could not start recording: {str(e)}")
            
    def public_recording_loop(self):
        while self.is_recording:
            if not self.audio_recorder.record_chunk():
                break
            threading.Event().wait(0.1)

    def stop_public_recording(self):
        if self.is_recording:
            print("Stopping recording...")
            self.is_recording = False
            self.record_button.config(
                text="🎤 Record", 
                bg="SystemButtonFace",
                fg="black",
                font=("Arial", 9, "normal")
            )
        
            if hasattr(self, 'recording_status'):
                self.recording_status.config(text="Processing audio...")
        
            # CRITICAL: Wait for recording thread to finish
            if self.recording_thread and self.recording_thread.is_alive():
                self.recording_thread.join(timeout=2.0)
        
            try:
                audio_data, filename, duration = self.audio_recorder.stop_recording()
                print(f"Audio data received: {audio_data is not None}, Filename: {filename}, Duration: {duration}")
            
                if hasattr(self, 'recording_status'):
                    self.recording_status.config(text="")
            
                if audio_data and filename and duration:
                    try:
                        audio_msg = f"AUDIO:{audio_data}:{filename}:{duration}"
                        print(f"Sending audio message: {len(audio_msg)} chars")
                        self.send_message(audio_msg)
                
                        timestamp = datetime.now().strftime('%H:%M:%S')
                        # Display immediately for self
                        self.after(100, lambda: self.display_public_audio(
                            f"[{timestamp}] {self.name_text.get()} sent audio: {filename} ({duration})", 
                            audio_data, 
                            "self"
                        ))
                    
                        print(f"Audio sent successfully: {filename}")
                
                    except Exception as e:
                        print(f"Send error: {e}")
                        messagebox.showerror("Error", f"Failed to send audio: {str(e)}")
                else:
                    print("No valid audio data received")
                    messagebox.showwarning("Warning", "No audio was recorded or processing failed")
                
            except Exception as e:
                print(f"Error in stop_recording: {e}")
                messagebox.showerror("Error", f"Recording failed: {str(e)}")

    def display_public_audio(self, prefix_text, audio_data, sender_type="other"):
        try:
            print(f"Displaying audio: {prefix_text}, data_length={len(audio_data)}, sender_type={sender_type}")
        
            if sender_type == "self":
                self.main_textbox.tag_config("self_audio", foreground="blue")
                self.main_textbox.insert(tk.END, f"\n{prefix_text}\n", "self_audio")
            else:
                self.main_textbox.insert(tk.END, f"\n{prefix_text}\n")
        
            # Create button frame
            button_frame = tk.Frame(self.main_textbox)
        
            def play_audio_with_feedback():
                play_btn.config(text="🔊 Playing...", bg="lightgreen", state="disabled")
            
                def play_thread():
                    try:
                        print(f"Playing audio: {len(audio_data)} bytes")
                        self.audio_recorder.play_audio_from_base64(audio_data)
                        # Use after() for thread-safe GUI update
                        self.after(100, lambda: play_btn.config(text="▶️ Play", bg="SystemButtonFace", state="normal"))
                    except Exception as e:
                        print(f"Error playing audio: {e}")
                        self.after(100, lambda: play_btn.config(text="❌ Error", bg="red", state="normal"))
            
                threading.Thread(target=play_thread, daemon=True).start()
        
            play_btn = tk.Button(button_frame, text="▶️ Play", command=play_audio_with_feedback)
            play_btn.pack(side="left", padx=5)
        
            # Add debug info
            debug_label = tk.Label(button_frame, text=f"({len(audio_data)} bytes)", fg="gray", font=("Arial", 8))
            debug_label.pack(side="left", padx=5)
        
            self.main_textbox.window_create(tk.END, window=button_frame)
            self.main_textbox.insert(tk.END, "\n\n")
            self.main_textbox.see(tk.END)
        
            print("Audio display completed successfully")
        
        except Exception as e:
            print(f"Error displaying audio: {e}")
            import traceback
            traceback.print_exc()
        
            # Fallback display
            self.main_textbox.insert(tk.END, f"\n{prefix_text} [Audio display failed]\n\n")
            self.main_textbox.see(tk.END)

    def capture_image_from_camera(self):
         cap = cv2.VideoCapture(0)
         """Capture image from camera and return as base64 string"""
   
    
         if not cap.isOpened():
             messagebox.showerror("Error", "Could not access camera")
             return None, None
    
         print("Camera opened. Press SPACE to take picture, ESC to cancel")
    
         while True:
             ret, frame = cap.read()
             if not ret:
                 break
            
             # Display the frame
             cv2.imshow('Camera - Press SPACE to capture, ESC to cancel', frame)
        
             key = cv2.waitKey(1) & 0xFF
             if key == 32: 
            # Convert BGR to RGB
                 frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
                 # Convert to PIL Image
                 pil_image = Image.fromarray(frame_rgb)
            
                  # Resize if needed
                 pil_image.thumbnail((800, 600), Image.Resampling.LANCZOS)
            
                 # Convert to base64
                 buffer = io.BytesIO()
                 pil_image.save(buffer, format='JPEG')
                 image_data = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
                 cap.release()
                 cv2.destroyAllWindows()
            
                 timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                 filename = f"camera_capture_{timestamp}.jpg"
            
                 return image_data, filename
            
             elif key == 27:  # Escape pressed
                 break
    
         cap.release()
         cv2.destroyAllWindows()
         return None, None
    
    def take_and_send_public_picture(self):
        """Take picture with camera and send to public chat"""
        image_data, filename = self.capture_image_from_camera()
        if image_data and filename:
            try:
                # Send using existing image protocol
                img_msg = f"IMAGE:{image_data}:{filename}"
                self.send_message(img_msg)
            
                timestamp = datetime.now().strftime('%H:%M:%S')
                self.display_image(f"[{timestamp}] {self.name_text.get()} sent image: {filename}", image_data, "self")
            
            except Exception as e:
                messagebox.showerror("Error", f"Failed to send camera image: {str(e)}")

    # NEW: Proper message sending with length prefix
    def send_message(self, message):
        """Send message with length prefix to ensure complete transmission"""
        try:
            msg_bytes = message.encode('utf-8')
            msg_length = len(msg_bytes)
            # Send length first (4 bytes), then the message
            self.client_socket.send(struct.pack('!I', msg_length))
            self.client_socket.send(msg_bytes)
        except Exception as e:
            print(f"Error sending message: {e}")

    # NEW: Proper message receiving with length prefix
    def receive_message(self):
        """Receive complete message using length prefix"""
        try:
            # First, receive the message length (4 bytes)
            length_data = self.receive_exact(4)
            if not length_data:
                return None
            
            msg_length = struct.unpack('!I', length_data)[0]
            
            # Then receive the exact message
            message_data = self.receive_exact(msg_length)
            if not message_data:
                return None
                
            return message_data.decode('utf-8')
        except Exception as e:
            print(f"Error receiving message: {e}")
            return None

    def receive_exact(self, length):
        """Receive exact number of bytes"""
        data = b''
        while len(data) < length:
            chunk = self.client_socket.recv(length - len(data))
            if not chunk:
                return None
            data += chunk
        return data
       
    def connect_to_server(self):
        try:   
            self.client_socket.connect((self.host, self.port))
            
            # Send session token instead of username
            self.send_message(self.session_token)
        
            #self.name_label["state"] = "disable"
            #self.name_text["state"] = "disable"
            #self.connect_button["state"] = "disable"
            #self.refresh_button["state"] = "normal"
        
            com_thread = threading.Thread(target=self.listen_to_server)
            com_thread.daemon = True
            com_thread.start()
            time.sleep(0.5)  # Small delay to ensure connection is established
            self.refresh_user_status()
        except Exception as e:
            messagebox.showerror("Connection Error", f"Could not connect to server: {e}")
            self.logout()
                
    def send_to_server(self):
        message = self.input_box.get()
        if not message.strip():
            return
            
        self.input_box.delete(0, 'end')
        timestamp = datetime.now().strftime('%H:%M:%S')
        if self.ephemeral_var.get():
            expire_seconds = self.expire_time.get()
            send_msg = f"EPHEMERAL:{expire_seconds}:{message}"
            display_msg = f'\n[{timestamp}] {self.name_text.get()} (🕐{expire_seconds}s):\n     {message}'
        else:
            send_msg = message
            display_msg = f'\n[{timestamp}] {self.name_text.get()}:\n     {message}'
    
        # Send message using new method
        self.send_message(send_msg)
        
        # Display own public message
        self.main_textbox.tag_config("self_message", foreground="blue")
        self.main_textbox.insert(tk.END, display_msg, "self_message")
        self.main_textbox.see(tk.END)

    def listen_to_server(self):
        history_loading = True
        while True:
            try:
                # Use new message receiving method
                message = self.receive_message()
                if not message:
                    break
                
                # Handle history messages
                if message.startswith("HISTORY_"):
                    if message == "HISTORY_END":
                       history_loading = False
                       continue
                   # Parse history message
                    parts = message.split(':', 4)
                    if len(parts) >= 4:
                        msg_type = parts[0]
                        timestamp = parts[1]
                        sender = parts[2]
                        content = parts[3]
                    
                        if msg_type == "HISTORY_TEXT":
                            self.display_history_message(f"[{timestamp}] {sender}: {content}")
                        elif msg_type == "HISTORY_IMAGE":
                            filename = parts[4] if len(parts) > 4 else "image"
                            self.display_image(f"[{timestamp}] {sender} sent image: {filename}", content, "history")
                        elif msg_type == "HISTORY_AUDIO":
                            filename = parts[4] if len(parts) > 4 else "audio"
                            duration = parts[5] if len(parts) > 5 else "unknown"
                            self.display_public_audio(f"[{timestamp}] {sender} sent audio: {filename} ({duration})", content, "history")
                        elif msg_type == "HISTORY_VIDEO":
                            filename = parts[4] if len(parts) > 4 else "video"
                            duration = parts[5] if len(parts) > 5 else "unknown"
                            self.display_public_video(f"[{timestamp}] {sender} sent video: {filename} ({duration})", content, "history")
                            continue

                 # NEW: Handle user status list
                elif message.startswith("USERSTATUSLIST:"):
                    user_status_data = message[15:]  # Remove "USERSTATUSLIST:"
                    self.parse_user_status_list(user_status_data)
                    continue
                # Handle special server messages
                elif message.startswith("USERLIST:"):
                    user_list = message[9:].split(',') if message[9:] else []
                    self.update_user_list(user_list)
                elif message.startswith("USERJOIN:"):
                    new_user = message[9:]
                    if new_user not in self.connected_users:
                        self.connected_users.append(new_user)
                        self.update_user_listbox()
                elif message.startswith("USERLEAVE:"):
                    left_user = message[10:]
                    if left_user in self.connected_users:
                        self.connected_users.remove(left_user)
                        self.update_user_listbox()
                        if left_user in self.private_chat_windows:
                            self.private_chat_windows[left_user].window.destroy()
                            del self.private_chat_windows[left_user]
                elif message.startswith("PRIVATEMSG:"):
                    parts = message.split(':', 2)
                    if len(parts) >= 3:
                        sender = parts[1]
                        private_msg = parts[2]
                        timestamp = datetime.now().strftime('%H:%M:%S')
                        # Create consistent chat key
                        current_username = self.current_user['username']
                        chat_participants = sorted([current_username, sender])
                        chat_key = f"{chat_participants[0]}_{chat_participants[1]}"
        
                        if chat_key not in self.private_chat_windows:
                            # Always use the OTHER person's username (not current user)
                            other_person = sender if sender != current_username else chat_participants[1]
                            self.private_chat_windows[chat_key] = PrivateChatWindow(self, other_person)
        
                        self.private_chat_windows[chat_key].add_message(f"[{timestamp}] {sender}: {private_msg}", "other")
                        self.private_chat_windows[chat_key].window.lift()
                        self.private_chat_windows[chat_key].window.focus_force()
                        
                
                elif message.startswith("PUBLICIMAGE:"):
                    parts = message.split(':', 3)
                    if len(parts) >= 4:
                        sender = parts[1]
                        image_data = parts[2]
                        filename = parts[3]
                        timestamp = datetime.now().strftime('%H:%M:%S')
                        self.display_image(f"[{timestamp}] {sender} sent image: {filename}", image_data, "other")

                elif message.startswith("PRIVATEIMAGE:"):
                    parts = message.split(':', 3)
                    if len(parts) >= 4:
                        sender = parts[1]
                        image_data = parts[2]
                        filename = parts[3]
                        timestamp = datetime.now().strftime('%H:%M:%S')
                         # Create consistent chat key
                        current_username = self.current_user['username']
                        chat_participants = sorted([current_username, sender])
                        chat_key = f"{chat_participants[0]}_{chat_participants[1]}"

                        if chat_key not in self.private_chat_windows:
                            other_person = sender if sender != current_username else chat_participants[1]
                            self.private_chat_windows[chat_key] = PrivateChatWindow(self, other_person)
                        
                        self.private_chat_windows[chat_key].display_private_image(f"[{timestamp}] {sender} sent image: {filename}", image_data, "other")
                        self.private_chat_windows[chat_key].window.lift()

                elif message.startswith("PUBLICAUDIO:"):
                    parts = message.split(':', 4)
                    if len(parts) >= 5:
                        sender = parts[1]
                        audio_data = parts[2]
                        filename = parts[3]
                        duration = parts[4]
                        timestamp = datetime.now().strftime('%H:%M:%S')
                        self.display_public_audio(f"[{timestamp}] {sender} sent audio: {filename} ({duration})", audio_data, "other")

                elif message.startswith("PRIVATEAUDIO:"):
                    parts = message.split(':', 4)
                    if len(parts) >= 5:
                        sender = parts[1]
                        audio_data = parts[2]
                        filename = parts[3]
                        duration = parts[4]
                        timestamp = datetime.now().strftime('%H:%M:%S')

                        # Create consistent chat key
                    current_username = self.current_user['username']
                    chat_participants = sorted([current_username, sender])
                    chat_key = f"{chat_participants[0]}_{chat_participants[1]}"

                    if chat_key not in self.private_chat_windows:
                        other_person = sender if sender != current_username else chat_participants[1]
                        self.private_chat_windows[chat_key] = PrivateChatWindow(self, other_person)
        
                    self.private_chat_windows[chat_key].display_private_audio(f"[{timestamp}] {sender} sent audio: {filename} ({duration})", audio_data, "other")
                    self.private_chat_windows[chat_key].window.lift()

                elif message.startswith("PUBLICVIDEO:"):
                    parts = message.split(':', 4)
                    if len(parts) >= 5:
                        sender = parts[1]
                        video_data = parts[2]
                        filename = parts[3]
                        duration = parts[4]
                        timestamp = datetime.now().strftime('%H:%M:%S')
                        self.display_public_video(f"[{timestamp}] {sender} sent video: {filename} ({duration})", video_data, "other")


                elif message.startswith("PRIVATEVIDEO:"):
                    parts = message.split(':', 4)
                    if len(parts) >= 5:
                        sender = parts[1]
                        video_data = parts[2]
                        filename = parts[3]
                        duration = parts[4]
                        timestamp = datetime.now().strftime('%H:%M:%S')

                        # Create consistent chat key
                        current_username = self.current_user['username']
                        chat_participants = sorted([current_username, sender])
                        chat_key = f"{chat_participants[0]}_{chat_participants[1]}"

                    if chat_key not in self.private_chat_windows:
                        other_person = sender if sender != current_username else chat_participants[1]
                        self.private_chat_windows[chat_key] = PrivateChatWindow(self, other_person)
        
                    self.private_chat_windows[chat_key].display_private_video(f"[{timestamp}] {sender} sent video: {filename} ({duration})", video_data, "other")
                    self.private_chat_windows[chat_key].window.lift() 

                elif message.startswith("PUBLICFILE:"):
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
                    # Similar handling for private files...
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
                
                elif message.startswith("PRIVATE_HISTORY_TEXT:"):
                    parts = message.split(':', 4)
                    if len(parts) >= 5:
                        target_username = parts[1]
                        timestamp = parts[2]
                        sender = parts[3]
                        content = parts[4]
        
                        history_text = f"[{timestamp}] {sender}: {content}"
                        self.display_private_history_message(target_username, history_text)

                elif message.startswith("PRIVATE_HISTORY_IMAGE:"):
                    parts = message.split(':', 5)
                    if len(parts) >= 6:
                        target_username = parts[1]
                        timestamp = parts[2]
                        sender = parts[3]
                        image_data = parts[4]
                        filename = parts[5]
        
                        prefix_text = f"[{timestamp}] {sender} sent image: {filename}"
                        self.display_private_history_image(target_username, prefix_text, image_data)

                elif message.startswith("PRIVATE_HISTORY_AUDIO:"):
                    parts = message.split(':', 6)
                    if len(parts) >= 7:
                        target_username = parts[1]
                        timestamp = parts[2]
                        sender = parts[3]
                        audio_data = parts[4]
                        filename = parts[5]
                        duration = parts[6]
        
                        prefix_text = f"[{timestamp}] {sender} sent audio: {filename} ({duration})"
                        self.display_private_history_audio(target_username, prefix_text, audio_data)

                elif message.startswith("PRIVATE_HISTORY_VIDEO:"):
                    parts = message.split(':', 6)
                    if len(parts) >= 7:
                        target_username = parts[1]
                        timestamp = parts[2]
                        sender = parts[3]
                        video_data = parts[4]
                        filename = parts[5]
                        duration = parts[6]
        
                        prefix_text = f"[{timestamp}] {sender} sent video: {filename} ({duration})"
                        self.display_private_history_video(target_username, prefix_text, video_data)

                elif message.startswith("PRIVATE_HISTORY_FILE:"):
                    parts = message.split(':', 5)
                    if len(parts) >= 6:
                        target_username = parts[1]
                        timestamp = parts[2]
                        sender = parts[3]
                        file_data = parts[4]
                        filename = parts[5]
        
                        # Handle file history display (you can extend this based on your file handling)
                        history_text = f"[{timestamp}] {sender} sent file: {filename}"
                        self.display_private_history_message(target_username, history_text)

                elif message.startswith("PRIVATE_HISTORY_END:"):
                    # History loading completed for this private chat
                    parts = message.split(':', 1)
                    if len(parts) >= 2:
                        target_username = parts[1]
                        # You can add any completion logic here if needed
                        pass

                else:
                    # Regular public message display
                    self.main_textbox.insert(tk.END, message)
                    self.main_textbox.see(tk.END)
            except Exception as e:
                print(f"Error in listen_to_server: {e}")
                break

    def parse_user_status_list(self, status_data):
        """Parse user status data from server"""
        if not status_data:
            return
        
        self.all_users_status = []
        
        for user_entry in status_data.split(','):
            if not user_entry.strip():
                continue
                
            parts = user_entry.split('|')
            if len(parts) >= 3:
                display_name = parts[0]
                status = parts[1]
                indicator = parts[2]
                
                # Extract username from display name or use display name as fallback
                # You might need to adjust this based on your user data structure
                username = display_name  # Modify as needed
                
                user_data = {
                    'username': username,
                    'display_name': display_name,
                    'status': status,
                    'indicator': indicator,
                    'last_seen': None  # You can extend the protocol to include this
                }
                
                self.all_users_status.append(user_data)
        
        # Update display
        self.update_user_status_display()
    def display_history_message(self, message):
        """Display a message from history"""
        self.main_textbox.tag_config("history", foreground="gray")
        self.main_textbox.insert(tk.END, message + "\n", "history")
        self.main_textbox.see(tk.END)

    def update_user_list(self, user_list):
        self.connected_users = user_list
        self.update_user_listbox()
    
    def update_user_listbox(self):
        self.users_listbox.delete(0, tk.END)
        current_user = self.name_text.get()
        for user in self.connected_users:
            if user != current_user:
                self.users_listbox.insert(tk.END, user)
    
    def refresh_user_list(self):
        self.send_message("GETUSERLIST")
    
    def open_private_chat(self, event):
        selection = self.users_listbox.curselection()
        if not  selection:
            return
        index = selection[0]
            
         # Get the selected username
        if hasattr(self.users_listbox, 'user_mapping') and index in self.users_listbox.user_mapping:
            selected_username = self.users_listbox.user_mapping[index]
        else:
            display_text = self.users_listbox.get(index)
            selected_username = display_text.split()[1]

        # Create consistent chat key
        current_username = self.current_user['username']
        chat_participants = sorted([current_username, selected_username])
        chat_key = f"{chat_participants[0]}_{chat_participants[1]}"

        # THIS IS THE KEY FIX - Only create ONE window per chat_key
        if chat_key not in self.private_chat_windows:
            self.private_chat_windows[chat_key] = PrivateChatWindow(self, selected_username)
    
        # Always bring the existing window to front
        self.private_chat_windows[chat_key].window.lift()
        self.private_chat_windows[chat_key].window.focus_force()
           

    def send_public_image(self):
        file_path = filedialog.askopenfilename(
            title="Select Image",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.gif *.bmp")]
        )
    
        if file_path:
            try:
                with Image.open(file_path) as img:
                    img.thumbnail((800, 600), Image.Resampling.LANCZOS)
 
                    buffer = io.BytesIO()
                    img.save(buffer, format='JPEG')
                    image_data = base64.b64encode(buffer.getvalue()).decode('utf-8')
                
                    filename = file_path.split('/')[-1]
                
                    img_msg = f"IMAGE:{image_data}:{filename}"
                    self.send_message(img_msg)
                
                    timestamp = datetime.now().strftime('%H:%M:%S')
                    self.display_image(f"[{timestamp}] {self.name_text.get()} sent image: {filename}", image_data, "self")
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to send image: {str(e)}")

    def display_image(self, prefix_text, image_data, sender_type="other"):
        try:
            if sender_type == "self":
                self.main_textbox.tag_config("self_image", foreground="blue")
                self.main_textbox.insert(tk.END, f"\n{prefix_text}\n", "self_image")
            else:
                self.main_textbox.insert(tk.END, f"\n{prefix_text}\n")
            
            # Decode and display image
            image_bytes = base64.b64decode(image_data)
            image = Image.open(io.BytesIO(image_bytes))
            image.thumbnail((300, 300), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(image)
        
            # Insert image
            self.main_textbox.image_create(tk.END, image=photo)
            self.main_textbox.insert(tk.END, "\n\n")
        
            # Keep reference
            if not hasattr(self.main_textbox, 'images'):
                self.main_textbox.images = []
            self.main_textbox.images.append(photo)
        
            self.main_textbox.see(tk.END)
        
        except Exception as e:
            self.main_textbox.insert(tk.END, f"\n{prefix_text} [Image failed to display]\n")
            self.main_textbox.see(tk.END)

    def display_private_history_message(self, target_username, message_text):
        """Display private chat history message"""
        # Find the correct private chat window
        current_username = self.current_user['username']
        chat_participants = sorted([current_username, target_username])
        chat_key = f"{chat_participants[0]}_{chat_participants[1]}"
    
        if chat_key in self.private_chat_windows:
            window = self.private_chat_windows[chat_key]
            window.chat_area.config(state='normal')
            window.chat_area.tag_config("history", foreground="gray")
            window.chat_area.insert(tk.END, message_text + "\n", "history")
            window.chat_area.config(state='disabled')
            window.chat_area.see(tk.END)

    def display_private_history_image(self, target_username, prefix_text, image_data):
        """Display private chat history image"""
        current_username = self.current_user['username']
        chat_participants = sorted([current_username, target_username])
        chat_key = f"{chat_participants[0]}_{chat_participants[1]}"
    
        if chat_key in self.private_chat_windows:
            window = self.private_chat_windows[chat_key]
            window.display_private_image(prefix_text, image_data, "history")

    def display_private_history_audio(self, target_username, prefix_text, audio_data):
        """Display private chat history audio"""
        current_username = self.current_user['username']
        chat_participants = sorted([current_username, target_username])
        chat_key = f"{chat_participants[0]}_{chat_participants[1]}"
    
        if chat_key in self.private_chat_windows:
            window = self.private_chat_windows[chat_key]
            window.display_private_audio(prefix_text, audio_data, "history")

    def display_private_history_video(self, target_username, prefix_text, video_data):
        """Display private chat history video"""
        current_username = self.current_user['username']
        chat_participants = sorted([current_username, target_username])
        chat_key = f"{chat_participants[0]}_{chat_participants[1]}"
    
        if chat_key in self.private_chat_windows:
            window = self.private_chat_windows[chat_key]
            window.display_private_video(prefix_text, video_data, "history")

if __name__ == '__main__':
    app = Client()
    app.mainloop()