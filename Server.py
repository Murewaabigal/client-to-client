import socket
import threading
from datetime import datetime
import struct
import time
from UserAuthentication import UserAuthenticationSystem
from db_manager import ChatHistoryManager
from UserStatusManager import UserStatusManager

class ServerManger:
    def __init__(self):
        self.server_socket = None
        self.clients = []
        self.client_usernames = {}
        self.auth_system = UserAuthenticationSystem()
        self.chat_manager = ChatHistoryManager()
        self.authenticated_users = {}  
        self.user_sessions = {}  
        self.status_manager = UserStatusManager()
        
        # Start cleanup thread
        self.start_status_cleanup_thread()
        self.start_ephemeral_cleanup_thread()
    def start_status_cleanup_thread(self):
        """Start background thread to clean up stale connections"""
        def cleanup_loop():
            while True:
                try:
                    time.sleep(60)  # Check every minute
                    self.status_manager.cleanup_stale_connections(timeout_minutes=2)
                except Exception as e:
                    print(f"Error in cleanup thread: {e}")
        
        cleanup_thread = threading.Thread(target=cleanup_loop, daemon=True)
        cleanup_thread.start()
    def start_ephemeral_cleanup_thread(self):
        def cleanup_loop():
            while True:
                try:
                    time.sleep(30)  # Check every 30 seconds
                    deleted = self.chat_manager.delete_expired_messages()
                    if deleted > 0:
                        print(f"Deleted {deleted} expired messages")
                except Exception as e:
                    print(f"Error in ephemeral cleanup: {e}")
    
        cleanup_thread = threading.Thread(target=cleanup_loop, daemon=True)
        cleanup_thread.start()
    def send_message(self, client_socket, message):
        #Send message with length prefix
        try:
            msg_bytes = message.encode('utf-8')
            msg_length = len(msg_bytes)
            # Send length first (4 bytes), then the message
            client_socket.send(struct.pack('!I', msg_length))
            client_socket.send(msg_bytes)
        except Exception as e:
            print(f"Error sending message: {e}")

    def receive_message(self, client_socket):
        #Receive complete message using length prefix
        try:
            # First, receive the message length (4 bytes)
            length_data = self.receive_exact(client_socket, 4)
            if not length_data:
                return None
            
            msg_length = struct.unpack('!I', length_data)[0]
            
            # Then receive the exact message
            message_data = self.receive_exact(client_socket, msg_length)
            if not message_data:
                return None
                
            return message_data.decode('utf-8')
        except Exception as e:
            print(f"Error receiving message: {e}")
            return None

    def receive_exact(self, client_socket, length):
        """Receive exact number of bytes"""
        data = b''
        while len(data) < length:
            chunk = client_socket.recv(length - len(data))
            if not chunk:
                return None
            data += chunk
        return data
    def get_local_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))  # Connect to Google DNS (doesn't actually send data)
            local_ip = s.getsockname()[0]
            s.close()
            return local_ip
        except:
            return '127.0.0.1'
    def set_up_server(self):
        host = self.get_local_ip()
        port = 5000
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.bind((host, port))
        self.clients = []
        self.client_usernames = {}
        self.server_socket.listen(5)
        actual_ip = self.get_local_ip()
        print(f"Server listening on all interfaces, port {port}")
        print(f"Connect using: {actual_ip}:{port}")
        
        while True:
            try:
                client_socket, address = self.server_socket.accept()
                print(f'Connection from {address}')
                
                # NEW: Expect session token instead of username
                session_token = self.receive_message(client_socket)
                if not session_token:
                    client_socket.close()
                    continue
            
                # Validate session
                validation = self.auth_system.validate_session(session_token)
                if not validation["success"]:
                    self.send_message(client_socket, "IN 4VALID_SESSION")
                    client_socket.close()
                    continue
            
                user_info = validation
                username = user_info['username']
                user_id = user_info['user_id']
            
                print(f'{username} connected (authenticated)')
                    
                
                self.clients.append(client_socket)
                self.client_usernames[client_socket] = username
                self.authenticated_users[session_token] = user_info
                self.user_sessions[user_id] = client_socket
                
                # NEW: Set user as online
                self.status_manager.set_user_online(user_id, session_token)
                # Add user to public chat in database
                self.chat_manager.add_user_to_public_chat(user_id)
            
               # Send chat history to the user
                self.send_chat_history(client_socket, user_id)
                # NEW: Send updated user list with status
                self.broadcast_user_status_update()
                # Send list of connected users to the new client
                self.send_user_list(client_socket)
                
                # Notify all clients about the new user
                self.broadcast_user_joined(username, client_socket)
                
                client_thread = threading.Thread(target=self.handle_client, args=(client_socket, username))
                client_thread.start()
            except Exception as e:
                print(f"Error accepting connection: {e}")
    def broadcast_user_status_update(self):
        """Send updated user list with online/offline status to all clients"""
        users_with_status = self.status_manager.get_all_users_with_status()
        
        # Format: USERNAME|STATUS (online/offline)
        user_status_list = []
        for user in users_with_status:
            status_indicator = "🟢" if user['status'] == 'online' else "⚫"
            user_status_list.append(f"{user['display_name']}|{user['status']}|{status_indicator}")
        
        status_msg = f"USERSTATUSLIST:{','.join(user_status_list)}"
        
        for sock in self.clients:
            try:
                self.send_message(sock, status_msg)
            except:
                pass
    def send_chat_history(self, client_socket, user_id):
        """Send chat history to newly connected user"""
        try:
            # Get public chat history
            public_conv_id = self.chat_manager.get_or_create_public_conversation()
            history = self.chat_manager.get_conversation_history(public_conv_id, limit=50)
        
            # Send history messages
            for message in history:
                timestamp = message['sent_at'][:19]
                sender = message['sender_display_name']
            
                if message['message_type'] == 'text':
                    history_msg = f"HISTORY_TEXT:{timestamp}:{sender}:{message['message_content']}"
                    self.send_message(client_socket, history_msg)
                elif message['message_type'] == 'image':
                    history_msg = f"HISTORY_IMAGE:{timestamp}:{sender}:{message['message_content']}:{message['file_name']}"
                    self.send_message(client_socket, history_msg)
                elif message['message_type'] == 'audio':
                    history_msg = f"HISTORY_AUDIO:{timestamp}:{sender}:{message['message_content']}:{message['file_name']}:{message['duration']}"
                    self.send_message(client_socket, history_msg)
                elif message['message_type'] == 'video':
                    history_msg = f"HISTORY_VIDEO:{timestamp}:{sender}:{message['message_content']}:{message['file_name']}:{message['duration']}"
                    self.send_message(client_socket, history_msg)
        
            # Send end of history marker
            self.send_message(client_socket, "HISTORY_END")
        
        except Exception as e:
            print(f"Error sending chat history: {e}")

    def handle_public_video(self, sender_socket, message):
        """Handle public video messages"""
        try:
            sender_username = self.client_usernames[sender_socket]
            print(f"Handling public video from {sender_username}")
        
            parts = message.split(':', 3)  # VIDEO:base64_data:filename:duration
            if len(parts) >= 4:
                video_data = parts[1]
                filename = parts[2]
                duration = parts[3]
            
                print(f"Video parts: filename={filename}, duration={duration}, data_length={len(video_data)}")
            
                video_message = f"PUBLICVIDEO:{sender_username}:{video_data}:{filename}:{duration}"
                print(f"Broadcasting video message: {len(video_message)} chars")
            
                self.broadcast_message(video_message, exclude=sender_socket)
                print("Video broadcast completed")
            else:
                print(f"Invalid video message format: {len(parts)} parts")
        except Exception as e:
            print(f"Error in handle_public_video: {e}")
            import traceback
            traceback.print_exc()

    def handle_private_video(self, sender_socket, message):
        """Handle private video messages"""
        try:
            parts = message.split(':', 4)  # PRIVATEVIDEO:target:base64_data:filename:duration
            if len(parts) >= 5:
                target_username = parts[1]
                video_data = parts[2]
                filename = parts[3]
                duration = parts[4]
                sender_username = self.client_usernames[sender_socket]
            
                print(f"Private video from {sender_username} to {target_username}: {filename} ({duration})")
            
                # Find target socket
                target_socket = None
                for socket, username in self.client_usernames.items():
                    if username == target_username:
                        target_socket = socket
                        break
            
                if target_socket:
                    response = f"PRIVATEVIDEO:{sender_username}:{video_data}:{filename}:{duration}"
                    try:
                        self.send_message(target_socket, response)
                        print(f"Private video sent successfully to {target_username}")
                    except Exception as e:
                        print(f"Failed to send private video to {target_username}: {e}")
                        error_msg = f"PRIVATEERROR:Failed to send video to '{target_username}'"
                        self.send_message(sender_socket, error_msg)
                else:
                    error_msg = f"PRIVATEERROR:User '{target_username}' not found or offline"
                    self.send_message(sender_socket, error_msg)
            else:
                print(f"Invalid private video message format: {len(parts)} parts")
        except Exception as e:
            print(f"Error in handle_private_video: {e}")
            import traceback
            traceback.print_exc()

    def handle_public_audio(self, sender_socket, message):
        sender_username = self.client_usernames[sender_socket]
        parts = message.split(':', 3)  # AUDIO:base64_data:filename:duration
        if len(parts) >= 4:
            audio_data = parts[1]
            filename = parts[2]
            duration = parts[3]
         
            audio_message = f"PUBLICAUDIO:{sender_username}:{audio_data}:{filename}:{duration}"
            self.broadcast_message(audio_message, exclude=sender_socket)

    def handle_private_audio(self, sender_socket, message):
        try:
            sender_username = self.client_usernames[sender_socket]
            print(f"Handling public audio from {sender_username}")
        
            parts = message.split(':', 3)
            if len(parts) >= 4:
                audio_data = parts[1]
                filename = parts[2]
                duration = parts[3]
            
                print(f"Audio parts: filename={filename}, duration={duration}, data_length={len(audio_data)}")
            
                audio_message = f"PUBLICAUDIO:{sender_username}:{audio_data}:{filename}:{duration}"
                print(f"Broadcasting audio message: {len(audio_message)} chars")
            
                self.broadcast_message(audio_message, exclude=sender_socket)
                print("Audio broadcast completed")
            else:
                print(f"Invalid audio message format: {len(parts)} parts")
        except Exception as e:
            print(f"Error in handle_public_audio: {e}")
            import traceback
            traceback.print_exc()

    def send_user_list(self, client_socket):
        user_list = list(self.client_usernames.values())
        user_list_msg = f"USERLIST:{','.join(user_list)}"
        self.send_message(client_socket, user_list_msg)

    
    def broadcast_user_joined(self, username, new_client_socket):
        join_msg = f"USERJOIN:{username}"
        for sock in self.clients:
            if sock != new_client_socket:
                try:
                    self.send_message(sock, join_msg)
                except:
                    pass
    
    def broadcast_user_left(self, username):
        leave_msg = f"USERLEAVE:{username}"
        for sock in self.clients:
            try:
                self.send_message(sock, leave_msg)
            except:
                pass

    def handle_public_image(self, sender_socket, message):
        sender_username = self.client_usernames[sender_socket]
        parts = message.split(':', 2)
        if len(parts) >= 3:
            image_data = parts[1]
            filename = parts[2]
             
            image_message = f"PUBLICIMAGE:{sender_username}:{image_data}:{filename}"
            self.broadcast_message(image_message, exclude=sender_socket)
        
    def handle_private_image(self, sender_socket, message):
        parts = message.split(':', 3)
        if len(parts) >= 4:
            target_username = parts[1]
            image_data = parts[2]
            filename = parts[3]
            sender_username = self.client_usernames[sender_socket]
    
            target_socket = None
            for socket, username in self.client_usernames.items():
                if username == target_username:
                    target_socket = socket
                    break
        
            if target_socket:
                response = f"PRIVATEIMAGE:{sender_username}:{image_data}:{filename}"
                try:
                    self.send_message(target_socket, response)
                except:
                    error_msg = f"PRIVATEERROR:Failed to send to '{target_username}'"
                    self.send_message(sender_socket, error_msg)
            else:
                error_msg = f"PRIVATEERROR:User '{target_username}' not found or offline"
                self.send_message(sender_socket, error_msg)

    def broadcast_message(self, message, exclude=None):
        for sock in self.clients:
            if sock == exclude:
                continue
            try:
                self.send_message(sock, message)
            except:
                pass

    def handle_public_file(self, sender_socket, message):
        """Handle public file messages"""
        try:
            sender_username = self.client_usernames[sender_socket]
            print(f"Handling public file from {sender_username}")
        
            parts = message.split(':', 5)  # FILE:base64_data:filename:size:mime_type:checksum
            if len(parts) >= 6:
                encoded_data = parts[1]
                filename = parts[2]
                file_size = parts[3]
                mime_type = parts[4]
                checksum = parts[5]
            
                print(f"File details: {filename}, {file_size} bytes, {mime_type}")
            
                # Get user info for database
                user_info = None
                for token, info in self.authenticated_users.items():
                    if info['username'] == sender_username:
                        user_info = info
                        break
            
                if user_info:
                    user_id = user_info['user_id']
                    public_conv_id = self.chat_manager.get_or_create_public_conversation()
                
                    # Save to database
                    self.chat_manager.save_message(
                        sender_id=user_id,
                        conversation_id=public_conv_id,
                        message_type='file',
                        message_content=encoded_data,
                        file_name=filename,
                        file_size=int(file_size),
                        duration=None,  # Not applicable for files
                        metadata={
                            'mime_type': mime_type,
                            'checksum': checksum
                        }
                    )
            
                # Broadcast to other clients
                file_message = f"PUBLICFILE:{sender_username}:{encoded_data}:{filename}:{file_size}:{mime_type}:{checksum}"
                print(f"Broadcasting file message: {len(file_message)} chars")
            
                self.broadcast_message(file_message, exclude=sender_socket)
                print("File broadcast completed")
            else:
                print(f"Invalid file message format: {len(parts)} parts")
        except Exception as e:
            print(f"Error in handle_public_file: {e}")
            import traceback
            traceback.print_exc()
    
    def handle_private_file(self, sender_socket, message):
        """Handle private file messages"""
        try:
            parts = message.split(':', 6)  # PRIVATEFILE:target:base64_data:filename:size:mime_type:checksum
            if len(parts) >= 7:
                target_username = parts[1]
                encoded_data = parts[2]
                filename = parts[3]
                file_size = parts[4]
                mime_type = parts[5]
                checksum = parts[6]
                sender_username = self.client_usernames[sender_socket]
            
                print(f"Private file from {sender_username} to {target_username}: {filename} ({file_size} bytes)")
            
                # Get user info for database
                sender_info = None
                for token, info in self.authenticated_users.items():
                    if info['username'] == sender_username:
                        sender_info = info
                        break
            
                if sender_info:
                    sender_user_id = sender_info['user_id']
                
                    # Get target user info
                    target_user = self.auth_system.get_user_by_username(target_username)
                    if target_user["success"]:
                        target_user_id = target_user["user_id"]
                    
                        # Get or create private conversation
                        private_conv_id = self.chat_manager.get_or_create_private_conversation(
                            sender_user_id, target_user_id
                        )
                    
                        # Save to database
                        self.chat_manager.save_message(
                            sender_id=sender_user_id,
                            conversation_id=private_conv_id,
                            message_type='file',
                            message_content=encoded_data,
                            file_name=filename,
                            file_size=int(file_size),
                            duration=None,
                            metadata={
                                'mime_type': mime_type,
                                'checksum': checksum
                            }
                        )
            
                # Find target socket
                target_socket = None
                for socket, username in self.client_usernames.items():
                    if username == target_username:
                        target_socket = socket
                        break
            
                if target_socket:
                    response = f"PRIVATEFILE:{sender_username}:{encoded_data}:{filename}:{file_size}:{mime_type}:{checksum}"
                    try:
                        self.send_message(target_socket, response)
                        print(f"Private file sent successfully to {target_username}")
                    except Exception as e:
                        print(f"Failed to send private file to {target_username}: {e}")
                        error_msg = f"PRIVATEERROR:Failed to send file to '{target_username}'"
                        self.send_message(sender_socket, error_msg)
                else:
                    error_msg = f"PRIVATEERROR:User '{target_username}' not found or offline"
                    self.send_message(sender_socket, error_msg)
            else:
                print(f"Invalid private file message format: {len(parts)} parts")
        except Exception as e:
            print(f"Error in handle_private_file: {e}")
            import traceback
            traceback.print_exc()

    def handle_client(self, client_socket, username):
        try:
            # Get user info for this client
            user_info = None
            session_token = None
            for token, info in self.authenticated_users.items():
                if info['username'] == username:
                    user_info = info
                    session_token = token
                    break
        
            if not user_info:
                print(f"No user info found for {username}")
                return
        
            user_id = user_info['user_id']
            public_conv_id = self.chat_manager.get_or_create_public_conversation()
            while True:
                # Use new message receiving method
                message = self.receive_message(client_socket)
                if not message:
                    break
                
                timestamp = datetime.now().strftime('%H:%M:%S')
                
                # Handle logout message
                if message == "LOGOUT":
                    print(f'{timestamp} {username} logged out properly')
                    break
                # Handle private messages
                elif message.startswith('PRIVATE:'):
                    parts = message.split(':', 2)
                    if len(parts) >= 3:
                        target_username = parts[1]
                        private_message = parts[2]
                        
                        # Get target user info
                    target_user = self.auth_system.get_user_by_username(target_username)
                    if target_user["success"]:
                        target_user_id = target_user["user_id"]
                        
                        # Get or create private conversation
                        private_conv_id = self.chat_manager.get_or_create_private_conversation(
                            user_id, target_user_id
                        )
                        
                        # Save to database
                        self.chat_manager.save_message(
                            sender_id=user_id,
                            conversation_id=private_conv_id,
                            message_type='text',
                            message_content=private_message
                        )

                        target_socket = None
                        for sock, uname in self.client_usernames.items():
                            if uname == target_username:
                                target_socket = sock
                                break
                        
                        if target_socket:
                            print(f'[{timestamp}] PRIVATE {username} -> {target_username}: {private_message}')
                            private_msg = f'PRIVATEMSG:{username}:{private_message}'
                            try:
                                self.send_message(target_socket, private_msg)
                            except:
                                error_msg = f'PRIVATEERROR:Failed to send to "{target_username}"'
                                self.send_message(client_socket, error_msg)
                        else:
                            pass
                    continue
                 #NEW: Handle user status request
                elif message == "GETUSERSTATUS":
                    self.send_user_status_list(client_socket)
                    continue
                elif message.startswith("GET_PRIVATE_HISTORY:"):
                    # Format: GET_PRIVATE_HISTORY:other_username
                    parts = message.split(':', 1)
                    if len(parts) >= 2:
                        other_username = parts[1]
                        self.send_private_chat_history(client_socket, user_id, other_username)
                        continue
                elif message.startswith("IMAGE:"):
                    # Save public image to database
                    parts = message.split(':', 2)
                    if len(parts) >= 3:
                        image_data = parts[1]
                        filename = parts[2]
                    
                        self.chat_manager.save_message(
                            sender_id=user_id,
                            conversation_id=public_conv_id,
                            message_type='image',
                            message_content=image_data,
                            file_name=filename
                        )
                    print(f'[{timestamp}] {username} sent a public image')
                    self.handle_public_image(client_socket, message)
                    continue
                    
                elif message.startswith("PRIVATEIMAGE:"):
                    print(f'[{timestamp}] {username} sent a private image')
                    self.handle_private_image(client_socket, message)
                    continue
                
                elif message.startswith("FILE:"):
                    # Save public file to database (you'll add this logic)
                    parts = message.split(':', 5)
                    if len(parts) >= 6:
                        encoded_data = parts[1]
                        filename = parts[2]
                        file_size = parts[3]
                        mime_type = parts[4]
                        checksum = parts[5]
            
                        # Get user info for saving to database
                        user_info = None
                        for token, info in self.authenticated_users.items():
                            if info['username'] == username:
                                user_info = info
                                break
            
                        if user_info:
                            user_id = user_info['user_id']
                            public_conv_id = self.chat_manager.get_or_create_public_conversation()
                
                            # Save to database with metadata
                            self.chat_manager.save_message(
                                sender_id=user_id,
                                conversation_id=public_conv_id,
                                message_type='file',
                                message_content=encoded_data,
                                file_name=filename,
                                file_size=int(file_size)
                            )
        
                    print(f'[{datetime.now().strftime("%H:%M:%S")}] {username} sent a public file: {filename}')
                    self.handle_public_file(client_socket, message)
                    continue
        
                elif message.startswith("PRIVATEFILE:"):
                    print(f'[{datetime.now().strftime("%H:%M:%S")}] {username} sent a private file')
                    self.handle_private_file(client_socket, message)
                    continue

                elif message == "GETUSERLIST":
                    self.send_user_list(client_socket)
                    continue
                
                elif message.startswith("AUDIO:"):
                    # Save public audio to database
                    parts = message.split(':', 3)
                    if len(parts) >= 4:
                        audio_data = parts[1]
                        filename = parts[2]
                        duration = parts[3]
                    
                        self.chat_manager.save_message(
                            sender_id=user_id,
                            conversation_id=public_conv_id,
                            message_type='audio',
                            message_content=audio_data,
                            file_name=filename,
                            duration=duration
                    )
                
                    print(f'[{timestamp}] {username} sent a public audio')
                    self.handle_public_audio(client_socket, message)
                    continue

                elif message.startswith("PRIVATEAUDIO:"):
                    print(f'[{timestamp}] {username} sent a private audio')
                    self.handle_private_audio(client_socket, message)
                    continue
                elif message.startswith("VIDEO:"):
                    # Save public video to database
                    parts = message.split(':', 3)
                    if len(parts) >= 4:
                        video_data = parts[1]
                        filename = parts[2]
                        duration = parts[3]
                    
                    self.chat_manager.save_message(
                        sender_id=user_id,
                        conversation_id=public_conv_id,
                        message_type='video',
                        message_content=video_data,
                        file_name=filename,
                        duration=duration
                    )
                    print(f'[{timestamp}] {username} sent a public video')
                    self.handle_public_video(client_socket, message)
                    continue


                elif message.startswith("PRIVATEVIDEO:"):
                    print(f'[{timestamp}] {username} sent a private video')
                    self.handle_private_video(client_socket, message)
                    continue
                
                elif message.startswith('EPHEMERAL:'):
                    parts = message.split(':', 2)
                    if len(parts) >= 3:
                        expire_seconds = int(parts[1])
                        actual_message = parts[2]
        
                    #Save with expiration
                    self.chat_manager.save_message(
                        sender_id=user_id,
                        conversation_id=public_conv_id,
                        message_type='text',
                        message_content=actual_message,
                        expires_in_seconds=expire_seconds
                    )
        
                    # Broadcast with expiration info
                    broadcast_msg = f'\n[{timestamp}] {username} (🕐{expire_seconds}s):\n  {actual_message}'
                    for sock in self.clients:
                        if sock == client_socket:
                            continue
                        try:
                            self.send_message(sock, broadcast_msg)
                        except:
                            pass
                        
                elif message.startswith('EPHEMERAL_PRIVATE:'):
                    parts = message.split(':', 3)
                    if len(parts) >= 4:
                        target_username = parts[1]
                        expire_seconds = int(parts[2])
                        private_message = parts[3]
        
                        # Save with expiration
                        target_user = self.auth_system.get_user_by_username(target_username)
                        if target_user["success"]:
                            target_user_id = target_user["user_id"]
                            private_conv_id = self.chat_manager.get_or_create_private_conversation(
                                user_id, target_user_id
                            )
            
                        self.chat_manager.save_message(
                            sender_id=user_id,
                            conversation_id=private_conv_id,
                            message_type='text',
                            message_content=private_message,
                            expires_in_seconds=expire_seconds
                        )
                        target_socket = self.get_socket_by_username(target_username)
                        if target_socket:
                            private_msg = f'PRIVATEMSG:{username}:🕐{expire_seconds}s: {private_message}'
                            self.send_message(target_socket, private_msg)
                else:
                    # Regular message handling
                    print(f'[{timestamp}] {username}: {message}')
                    # Save to database
                    self.chat_manager.save_message(
                        sender_id=user_id,
                        conversation_id=public_conv_id,
                        message_type='text',
                        message_content=message
                    )
                    # Broadcast to other clients
                    broadcast_msg = f'\n[{timestamp}] {username}:\n  {message}'
                    for sock in self.clients:
                        if sock == client_socket:
                            continue
                        try:
                            self.send_message(sock, broadcast_msg)
                        except:
                            pass
                    
        except ConnectionResetError:
            pass
        except Exception as e:
            print(f"Error handling client {username}: {e}")
        finally:
            # NEW: Set user offline when disconnecting
            if user_info:
                user_id = user_info['user_id']
                self.status_manager.set_user_offline(user_id)
                
                # Notify all clients about status change
                self.broadcast_user_status_update()
            client_socket.close()
            print(f'{username}\'s socket closed')
            if client_socket in self.clients:
                self.clients.remove(client_socket)
            
            if client_socket in self.client_usernames:
                self.broadcast_user_left(self.client_usernames[client_socket])
                del self.client_usernames[client_socket]

            # Clean up authentication info
        if user_info and session_token:
            if session_token in self.authenticated_users:
                del self.authenticated_users[session_token]
            if user_id in self.user_sessions:
                del self.user_sessions[user_id]
            # Logout from auth system
            self.auth_system.logout_user(session_token)
    def send_user_status_list(self, client_socket):
        """Send user status list to specific client"""
        users_with_status = self.status_manager.get_all_users_with_status()
        
        user_status_list = []
        for user in users_with_status:
            status_indicator = "🟢" if user['status'] == 'online' else "⚫"
            user_status_list.append(f"{user['display_name']}|{user['status']}|{status_indicator}")
        
        status_msg = f"USERSTATUSLIST:{','.join(user_status_list)}"
        self.send_message(client_socket, status_msg)  


    def send_private_chat_history(self, client_socket, requester_user_id, other_username):
        """Send private chat history between two users"""
        try:
            # Get the other user's ID
            other_user = self.auth_system.get_user_by_username(other_username)
            if not other_user["success"]:
                return
        
            other_user_id = other_user["user_id"]
        
            # Get or create private conversation
            private_conv_id = self.chat_manager.get_or_create_private_conversation(
                requester_user_id, other_user_id
            )
        
            # Get history
            history = self.chat_manager.get_conversation_history(private_conv_id, limit=50)
        
            # Send history messages
            for message in history:
                timestamp = message['sent_at'][:19]
                sender = message['sender_display_name']
            
                if message['message_type'] == 'text':
                    history_msg = f"PRIVATE_HISTORY_TEXT:{other_username}:{timestamp}:{sender}:{message['message_content']}"
                    self.send_message(client_socket, history_msg)
                elif message['message_type'] == 'image':
                    history_msg = f"PRIVATE_HISTORY_IMAGE:{other_username}:{timestamp}:{sender}:{message['message_content']}:{message['file_name']}"
                    self.send_message(client_socket, history_msg)
                elif message['message_type'] == 'audio':
                    history_msg = f"PRIVATE_HISTORY_AUDIO:{other_username}:{timestamp}:{sender}:{message['message_content']}:{message['file_name']}:{message['duration']}"
                    self.send_message(client_socket, history_msg)
                elif message['message_type'] == 'video':
                    history_msg = f"PRIVATE_HISTORY_VIDEO:{other_username}:{timestamp}:{sender}:{message['message_content']}:{message['file_name']}:{message['duration']}"
                    self.send_message(client_socket, history_msg)
                elif message['message_type'] == 'file':
                    history_msg = f"PRIVATE_HISTORY_FILE:{other_username}:{timestamp}:{sender}:{message['message_content']}:{message['file_name']}"
                    self.send_message(client_socket, history_msg)
        
            # Send end of history marker
            self.send_message(client_socket, f"PRIVATE_HISTORY_END:{other_username}")
        
        except Exception as e:
            print(f"Error sending private chat history: {e}")     
if __name__ == '__main__':
    server_manager = ServerManger()
    server_manager.set_up_server()