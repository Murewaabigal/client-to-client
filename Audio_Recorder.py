import pyaudio
import numpy as np
import pygame
import tempfile
import os
import time
import threading
import base64
from datetime import datetime
from pydub import AudioSegment


class AudioRecorder:
    def __init__(self):
        self.chunk = 1024
        self.sample_format = pyaudio.paInt16
        self.channels = 1
        self.fs = 44100
        self.recording = False
        self.frames = []
        self.p = None
        self.stream = None
        
        # Initialize pygame for audio playback
        try:
            pygame.mixer.quit()  # Quit any existing mixer
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
            print("Pygame mixer initialized successfully")
        except Exception as e:
            print(f"Failed to initialize pygame mixer: {e}")
        
    def start_recording(self):
        try:
            print("Initializing PyAudio...")
            self.p = pyaudio.PyAudio()
            
            # Check for available input devices
            input_devices = []
            for i in range(self.p.get_device_count()):
                device_info = self.p.get_device_info_by_index(i)
                if device_info['maxInputChannels'] > 0:
                    input_devices.append((i, device_info['name']))
                    print(f"Input device {i}: {device_info['name']}")
            
            if not input_devices:
                raise Exception("No input devices found")
            
            print(f"Opening audio stream...")
            self.stream = self.p.open(
                format=self.sample_format,
                channels=self.channels,
                rate=self.fs,
                frames_per_buffer=self.chunk,
                input=True,
                input_device_index=None  # Use default input device
            )
            
            self.recording = True
            self.frames = []
            print("Recording started successfully!")
            
        except Exception as e:
            print(f"Error starting recording: {e}")
            if self.p:
                self.p.terminate()
            raise e
        
    def record_chunk(self):
        if self.recording and self.stream:
            try:
                data = self.stream.read(self.chunk, exception_on_overflow=False)
                self.frames.append(data)
                return True
            except Exception as e:
                print(f"Error recording chunk: {e}")
                return False
        return False
        
    def stop_recording(self):
        print("AudioRecorder: Stopping recording...")
        if self.recording:
            self.recording = False
        
        # Close stream properly
            if self.stream:
                try:
                    self.stream.stop_stream()
                    self.stream.close()
                    print("Stream closed successfully")
                except Exception as e:
                    print(f"Error closing stream: {e}")
        
            sample_width = None
            if self.p:
                try:
                    sample_width = self.p.get_sample_size(self.sample_format)
                    self.p.terminate()
                    print("PyAudio terminated successfully")
                except Exception as e:
                    print(f"Error terminating PyAudio: {e}")
        
            if not self.frames:
                print("No audio frames recorded")
                return None, None, None
        
            try:
                print(f"Processing {len(self.frames)} audio frames...")
            
                # Convert raw audio data
                audio_data = b''.join(self.frames)
                print(f"Raw audio data length: {len(audio_data)} bytes")
            
                if len(audio_data) == 0:
                    print("Empty audio data")
                    return None, None, None
            
                # Convert to numpy array
                audio_array = np.frombuffer(audio_data, dtype=np.int16)
                print(f"Audio array shape: {audio_array.shape}")
            
                # Create AudioSegment
                audio = AudioSegment(
                    audio_array.tobytes(),
                    frame_rate=self.fs,
                    sample_width=sample_width or 2,  # Default to 2 if None
                    channels=self.channels
                )
            
                # Check if audio has content
                if len(audio) < 100:  # Less than 0.1 seconds
                    print("Audio too short")
                    return None, None, None
            
                print(f"AudioSegment created: {len(audio)}ms duration")
            
                # Create temp MP3 file
                temp_mp3_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp3')
                temp_mp3_path = temp_mp3_file.name
                temp_mp3_file.close()
            
                # Export to MP3
                audio.export(temp_mp3_path, format="mp3", bitrate="128k")
                print(f"MP3 exported to: {temp_mp3_path}")
            
                # Convert to base64
                with open(temp_mp3_path, 'rb') as f:
                    mp3_data = base64.b64encode(f.read()).decode('utf-8')
            
                duration_seconds = len(audio) / 1000.0
                filename = f"voice_note_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp3"
            
                print(f"MP3 processed successfully: {filename}, {duration_seconds:.1f}s, {len(mp3_data)} chars")
            
                # Clean up
                self._safe_delete(temp_mp3_path)
            
                return mp3_data, filename, f"{duration_seconds:.1f}s"
            
            except Exception as e:
                print(f"Error processing audio: {e}")
                import traceback
                traceback.print_exc()
                return None, None, None
    
        print("Recording was not active")
        return None, None, None
            
    def _safe_delete(self, file_path):
        """Safely delete file with retry logic"""
        try:
            if os.path.exists(file_path):    
                os.unlink(file_path)
                print(f"Deleted temp file: {file_path}")
        except PermissionError:
            # Retry after 2 seconds
            threading.Timer(2.0, lambda: self._safe_delete(file_path)).start()
        except Exception as e:
            print(f"Could not delete temp file {file_path}: {e}")
    
    def play_audio_from_base64(self, base64_data):
        """Play MP3 audio directly from base64 data"""
        try:
            print("Starting MP3 audio playback...")
            
            # Decode base64 to bytes
            audio_bytes = base64.b64decode(base64_data)
            
            # Create temp file for playback
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp3')
            temp_file_path = temp_file.name
            temp_file.write(audio_bytes)
            temp_file.close()
            
            print(f"Playing MP3 from: {temp_file_path}")
            
            # Load and play MP3
            pygame.mixer.music.load(temp_file_path)
            pygame.mixer.music.play()
            
            # Wait for playback to finish
            while pygame.mixer.music.get_busy():
                pygame.time.wait(100)
            
            print("MP3 playback finished")
            
            # Clean up
            self._safe_delete(temp_file_path)
                
        except Exception as e:
            print(f"Error playing MP3 audio: {e}")

    def create_mp3_from_raw_audio(self, raw_audio_data, sample_rate, sample_width, channels):
        """Create MP3 directly from raw audio data without WAV intermediate"""
        try:
            # Convert raw bytes to AudioSegment
            audio_segment = AudioSegment(
                raw_audio_data,
                frame_rate=sample_rate,
                sample_width=sample_width,
                channels=channels
            )
            
            # Create temporary MP3 file
            temp_mp3_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp3')
            temp_mp3_path = temp_mp3_file.name
            temp_mp3_file.close()
            
            # Export directly to MP3
            audio_segment.export(temp_mp3_path, format="mp3", bitrate="128k")
            
            return temp_mp3_path, len(audio_segment) / 1000.0  # Return path and duration in seconds
            
        except Exception as e:
            print(f"Error creating MP3 from raw audio: {e}")
            return None, None