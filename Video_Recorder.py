import cv2
import tempfile
import os
import time
import base64
from datetime import datetime

class VideoRecorder:
    def __init__(self):
        self.cap = None
        self.out = None
        self.recording = False
        self.temp_video_path = None
        self.fps = 20.0
        self.frame_width = 640
        self.frame_height = 480
        self.max_duration = 30  # Maximum recording duration in seconds
        self.start_time = None
        
    def start_recording(self):
        """Start video recording"""
        try:
            print("Starting video recording...")
            
            # Initialize camera
            self.cap = cv2.VideoCapture(0)
            if not self.cap.isOpened():
                raise Exception("Could not access camera")
            
            # Set camera properties
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.frame_width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.frame_height)
            self.cap.set(cv2.CAP_PROP_FPS, self.fps)
            
            # Create temporary file for video
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4')
            self.temp_video_path = temp_file.name
            temp_file.close()
            
             # Try different codecs for MP4
            codecs_to_try = [
                cv2.VideoWriter_fourcc(*'mp4v'),  # MPEG-4
                cv2.VideoWriter_fourcc(*'MJPG'),  # Motion JPEG
                cv2.VideoWriter_fourcc(*'XVID'),  # XVID
            ]
            
            self.out = None
            for fourcc in codecs_to_try:
                try:
                    self.out = cv2.VideoWriter(
                        self.temp_video_path, 
                        fourcc, 
                        self.fps, 
                        (self.frame_width, self.frame_height)
                    )
                    if self.out.isOpened():
                        print(f"Successfully initialized video writer with codec")
                        break
                    else:
                        self.out.release()
                        self.out = None
                except:
                    continue
            
            if not self.out or not self.out.isOpened():
                raise Exception("Could not initialize video writer with any codec")
            
            self.recording = True
            self.start_time = time.time()
            print("Video recording started successfully")
            return True
            
        except Exception as e:
            print(f"Error starting video recording: {e}")
            self.cleanup()
            raise e

    
    def record_frame(self):
        """Record a single frame"""
        if not self.recording or not self.cap or not self.out:
            return False, None
        
        try:
            # Check if max duration exceeded
            if time.time() - self.start_time > self.max_duration:
                print("Maximum recording duration reached")
                return False, None
            
            ret, frame = self.cap.read()
            if not ret:
                print("Failed to capture frame")
                return False, None
            
            # Write frame to video file
            self.out.write(frame)
            
            # Return frame for preview
            return True, frame
            
        except Exception as e:
            print(f"Error recording frame: {e}")
            return False, None
    
    def stop_recording(self):
        """Stop recording and process video"""
        try:
            print("Stopping video recording...")
            
            if not self.recording:
                return None, None, None
            
            self.recording = False
            duration = time.time() - self.start_time if self.start_time else 0
            
            # Release resources
            if self.cap:
                self.cap.release()
            if self.out:
                self.out.release()
            
            cv2.destroyAllWindows()
            
            if not self.temp_video_path or not os.path.exists(self.temp_video_path):
                print("No video file created")
                return None, None, None
            
            # Check if video file has content
            if os.path.getsize(self.temp_video_path) < 1000:  # Less than 1KB
                print("Video file too small")
                self.cleanup()
                return None, None, None
             # No conversion needed - already MP4
            print("Video already in MP4 format, no conversion needed")
            
            # Convert to base64
            with open(self.temp_video_path, 'rb') as video_file:
                video_data = base64.b64encode(video_file.read()).decode('utf-8')
            
            # Generate filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"video_note_{timestamp}.mp4"
            
            print(f"Video processed: {filename}, {duration:.1f}s, {len(video_data)} chars")
            
            # Cleanup
            self.cleanup_file(self.temp_video_path)
            
            return video_data, filename, f"{duration:.1f}s"
            
        except Exception as e:
            print(f"Error stopping video recording: {e}")
            self.cleanup()
            return None, None, None

    
    def cleanup(self):
        """Clean up resources"""
        self.recording = False
        
        if self.cap:
            self.cap.release()
        if self.out:
            self.out.release()
        
        cv2.destroyAllWindows()
        
        if self.temp_video_path:
            self.cleanup_file(self.temp_video_path)
    
    def cleanup_file(self, file_path):
        """Safely delete file"""
        try:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
                print(f"Cleaned up: {file_path}")
        except Exception as e:
            print(f"Could not delete {file_path}: {e}")
    
    def play_video_from_base64(self, base64_data):
        """Play video from base64 data"""
        try:
            print("Playing video...")
            
            # Decode base64
            video_bytes = base64.b64decode(base64_data)
            
            # Create temporary file
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4')
            temp_file.write(video_bytes)
            temp_video_path = temp_file.name
            temp_file.close()
            
            # Play video using OpenCV
            cap = cv2.VideoCapture(temp_video_path)
            
            if not cap.isOpened():
                raise Exception("Could not open video file")
            
            # Get video properties
            fps = cap.get(cv2.CAP_PROP_FPS)
            if fps == 0:
                fps = 20  # Default fallback
            
            frame_delay = int(1000 / fps)  # Delay between frames in ms
            
            window_name = "Video Player - Press ESC to close"
            cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(window_name, 640, 480)
            
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                cv2.imshow(window_name, frame)
                
                # Wait for frame delay or ESC key
                key = cv2.waitKey(frame_delay) & 0xFF
                if key == 27:  # ESC key
                    break
            
            # Cleanup
            cap.release()
            cv2.destroyWindow(window_name)
            
            # Delete temporary file
            try:
                os.remove(temp_video_path)
            except:
                pass
                
        except Exception as e:
            print(f"Error playing video: {e}")
            raise e
