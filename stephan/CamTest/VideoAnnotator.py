import cv2
import numpy as np
import pandas as pd
import os
import argparse
from datetime import datetime


class VideoAnnotator:
    """Standalone video annotator that creates annotated videos from detection CSV files."""
    
    def __init__(self):
        self.supported_video_formats = ['.mp4', '.avi', '.mov', '.mkv', '.wmv', '.flv']
        self.supported_csv_formats = ['.csv']
        
    def create_annotated_video(self, video_path, csv_path, output_path=None, show_progress=True):
        """
        Create an annotated video from detection results CSV.
        
        Args:
            video_path: Path to original video file
            csv_path: Path to CSV file with detection results
            output_path: Output path for annotated video (optional)
            show_progress: Whether to show progress updates
            
        Returns:
            Path to created annotated video or None if failed
        """
        
        # Validate inputs
        if not self._validate_inputs(video_path, csv_path):
            return None
        
        # Load detection data
        detection_df = self._load_detection_data(csv_path)
        if detection_df is None:
            return None
        
        # Set output path if not provided
        if output_path is None:
            output_path = self._generate_output_path(video_path, csv_path)
        
        # Try to create annotated video
        result = self._create_video_with_annotations(video_path, detection_df, output_path, show_progress)
        
        if result is None:
            print(f"\n🔄 First attempt failed. Trying alternative formats...")
            # Try with different settings
            result = self._create_video_alternative_formats(video_path, detection_df, output_path, show_progress)
        
        if result:
            self._print_usage_tips(result)
        
        return result
    
    def _create_video_alternative_formats(self, video_path, detection_df, output_path, show_progress):
        """Try creating video with alternative formats and settings."""
        
        alternatives = [
            # Try AVI with MJPG (most compatible)
            {'ext': '.avi', 'codec': 'MJPG', 'name': 'AVI with MJPG'},
            # Try AVI with XVID
            {'ext': '.avi', 'codec': 'XVID', 'name': 'AVI with XVID'},
            # Try lower FPS version
            {'ext': '.mp4', 'codec': 'X264', 'name': 'MP4 with reduced FPS', 'fps_div': 2},
            # Try uncompressed AVI (large file)
            {'ext': '.avi', 'codec': None, 'name': 'Uncompressed AVI'},
        ]
        
        for alt in alternatives:
            try:
                print(f"🔄 Trying: {alt['name']}")
                
                # Modify output path
                base_path = os.path.splitext(output_path)[0]
                alt_output_path = base_path + f"_alt{alt['ext']}"
                
                # Open input video
                cap = cv2.VideoCapture(video_path)
                if not cap.isOpened():
                    continue
                
                # Get video properties
                fps = cap.get(cv2.CAP_PROP_FPS)
                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                
                # Modify FPS if requested
                if 'fps_div' in alt:
                    fps = fps / alt['fps_div']
                
                # Setup video writer
                if alt['codec'] is None:
                    # Uncompressed
                    out = cv2.VideoWriter(alt_output_path, 0, fps, (width, height))
                else:
                    fourcc = cv2.VideoWriter_fourcc(*alt['codec'])
                    out = cv2.VideoWriter(alt_output_path, fourcc, fps, (width, height))
                
                if not out.isOpened():
                    cap.release()
                    out.release()
                    continue
                
                # Convert DataFrame to dictionary for faster lookup
                frame_data_dict = {}
                for _, row in detection_df.iterrows():
                    frame_data_dict[row['frame_id']] = row.to_dict()
                
                # Process frames
                frame_count = 0
                frame_skip = alt.get('fps_div', 1)
                
                while True:
                    ret, frame = cap.read()
                    if not ret:
                        break
                    
                    frame_count += 1
                    
                    # Skip frames if reducing FPS
                    if frame_count % frame_skip != 0:
                        continue
                    
                    # Get detection data for this frame
                    frame_data = frame_data_dict.get(frame_count, {})
                    
                    # Create annotated frame
                    annotated_frame = self._annotate_frame(frame, frame_data, frame_count)
                    
                    # Write frame to output video
                    out.write(annotated_frame)
                    
                    # Progress update
                    if show_progress and frame_count % 200 == 0:
                        progress = (frame_count / total_frames) * 100
                        print(f"  🎞️ Processing: {progress:.1f}% ({frame_count}/{total_frames})")
                
                cap.release()
                out.release()
                
                # Validate the created video
                if self._validate_created_video(alt_output_path):
                    print(f"✅ Alternative format successful: {alt['name']}")
                    return alt_output_path
                else:
                    os.remove(alt_output_path) if os.path.exists(alt_output_path) else None
                    
            except Exception as e:
                print(f"❌ Alternative format failed: {e}")
                continue
        
        print(f"❌ All alternative formats failed")
        return None
    
    def _print_usage_tips(self, video_path):
        """Print tips for opening the created video."""
        
        print(f"\n💡 Video Usage Tips:")
        print(f"📹 Created video: {os.path.basename(video_path)}")
        
        file_ext = os.path.splitext(video_path)[1].lower()
        
        if file_ext == '.avi':
            print(f"🎬 AVI format - Should work with most players")
            print(f"   Recommended players: VLC, MPC-HC, Windows Media Player")
        elif file_ext == '.mp4':
            print(f"🎬 MP4 format - Universal compatibility")
            print(f"   Recommended players: VLC, QuickTime, any modern player")
        
        print(f"📱 On Raspberry Pi, try:")
        print(f"   • VLC: sudo apt install vlc")
        print(f"   • OMXPlayer: omxplayer {video_path}")
        print(f"   • Browser: firefox {video_path}")
        
        print(f"🔧 If still having issues:")
        print(f"   • Try copying to desktop computer")
        print(f"   • Use: ffmpeg -i {video_path} -c copy output.mp4")
        print(f"   • Check file size: {os.path.getsize(video_path)/1024/1024:.2f} MB")
    
    def _validate_inputs(self, video_path, csv_path):
        """Validate input file paths and formats."""
        
        # Check video file
        if not os.path.exists(video_path):
            print(f"❌ Error: Video file not found: {video_path}")
            return False
        
        video_ext = os.path.splitext(video_path)[1].lower()
        if video_ext not in self.supported_video_formats:
            print(f"❌ Error: Unsupported video format: {video_ext}")
            print(f"   Supported formats: {', '.join(self.supported_video_formats)}")
            return False
        
        # Check CSV file
        if not os.path.exists(csv_path):
            print(f"❌ Error: CSV file not found: {csv_path}")
            return False
        
        csv_ext = os.path.splitext(csv_path)[1].lower()
        if csv_ext not in self.supported_csv_formats:
            print(f"❌ Error: Unsupported CSV format: {csv_ext}")
            return False
        
        return True
    
    def _load_detection_data(self, csv_path):
        """Load and validate detection data from CSV file."""
        
        try:
            print(f"📊 Loading detection data from: {os.path.basename(csv_path)}")
            df = pd.read_csv(csv_path)
            
            # Check required columns
            required_columns = ['frame_id', 'processed', 'detection_success', 'disk_angle', 'rod_angle']
            missing_columns = [col for col in required_columns if col not in df.columns]
            
            if missing_columns:
                print(f"❌ Error: Missing required columns in CSV: {missing_columns}")
                return None
            
            # Convert angles from radians to degrees if they appear to be in radians
            if self._angles_in_radians(df):
                print("🔄 Converting angles from radians to degrees...")
                df['disk_angle'] = np.rad2deg(df['disk_angle'])
                df['rod_angle'] = np.rad2deg(df['rod_angle'])
            
            # Print summary
            total_frames = len(df)
            processed_frames = len(df[df['processed'] == True])
            successful_detections = len(df[df['detection_success'] == True])
            
            print(f"📈 Data Summary:")
            print(f"  • Total frames: {total_frames:,}")
            print(f"  • Processed frames: {processed_frames:,}")
            print(f"  • Successful detections: {successful_detections:,}")
            print(f"  • Success rate: {(successful_detections/processed_frames)*100:.1f}% of processed frames")
            
            return df
            
        except Exception as e:
            print(f"❌ Error loading CSV file: {e}")
            return None
    
    def _angles_in_radians(self, df):
        """Detect if angles are stored in radians (typical range: -π to π)."""
        processed_df = df[df['processed'] == True]
        if len(processed_df) == 0:
            return False
        
        # Check if angles are in typical radian range
        max_disk_angle = processed_df['disk_angle'].max()
        max_rod_angle = processed_df['rod_angle'].max()
        
        # If max angle is less than 2π (≈6.28), likely in radians
        return max_disk_angle < 7 and max_rod_angle < 7
    
    def _generate_output_path(self, video_path, csv_path):
        """Generate output path for annotated video."""
        # Just remove the all_frames_ prefix from the CSV name set the annotated_ prefix and the ending should be removed as well
        output_path = os.path.splitext(csv_path)[0].replace('all_frames_', 'annotated_') + '.mp4'
        return output_path
    
    def _create_video_with_annotations(self, video_path, detection_df, output_path, show_progress):
        """Create the annotated video with overlays."""
        
        print(f"\n🎬 Creating annotated video...")
        print(f"📹 Input video: {os.path.basename(video_path)}")
        print(f"💾 Output video: {os.path.basename(output_path)}")
        
        # Open input video
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            print(f"❌ Error: Could not open video {video_path}")
            return None
        
        # Get video properties
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        print(f"📺 Video properties: {width}x{height} @ {fps:.2f}fps, {total_frames} frames")
        
        # Create output directory
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        # Setup video writer with codec fallback
        result = self._setup_video_writer(output_path, fps, width, height)
        if result is None or result[0] is None:
            cap.release()
            return None
        
        out, final_output_path = result
        
        # Convert DataFrame to dictionary for faster lookup
        frame_data_dict = {}
        for _, row in detection_df.iterrows():
            frame_data_dict[row['frame_id']] = row.to_dict()
        
        # Process each frame
        frame_count = 0
        
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                frame_count += 1
                
                # Get detection data for this frame
                frame_data = frame_data_dict.get(frame_count, {})
                
                # Create annotated frame
                annotated_frame = self._annotate_frame(frame, frame_data, frame_count)
                
                # Write frame to output video
                out.write(annotated_frame)
                
                # Progress update
                if show_progress and frame_count % 100 == 0:
                    progress = (frame_count / total_frames) * 100
                    print(f"  🎞️ Processing: {progress:.1f}% ({frame_count}/{total_frames})")
            
            # Close the video writer before validation
            out.release()
            cap.release()
            
            # Validate the created video
            if self._validate_created_video(final_output_path):
                print(f"✅ Annotated video created successfully!")
                print(f"📁 Output: {final_output_path}")
                return final_output_path
            else:
                print(f"❌ Video was created but appears to be invalid")
                return None
            
        except Exception as e:
            print(f"❌ Error during video creation: {e}")
            return None
            
        finally:
            if 'cap' in locals():
                cap.release()
            if 'out' in locals():
                out.release()
    
    def _validate_created_video(self, video_path):
        """Validate that the created video can be opened and read."""
        
        try:
            print(f"🔍 Validating created video...")
            
            # Check if file exists and has size > 0
            if not os.path.exists(video_path):
                print(f"❌ Video file doesn't exist: {video_path}")
                return False
            
            file_size = os.path.getsize(video_path)
            if file_size == 0:
                print(f"❌ Video file is empty: {video_path}")
                return False
            
            print(f"📊 Video file size: {file_size/1024/1024:.2f} MB")
            
            # Try to open with OpenCV
            test_cap = cv2.VideoCapture(video_path)
            if not test_cap.isOpened():
                print(f"❌ Cannot open video with OpenCV: {video_path}")
                test_cap.release()
                return False
            
            # Try to read first frame
            ret, frame = test_cap.read()
            if not ret or frame is None:
                print(f"❌ Cannot read frames from video: {video_path}")
                test_cap.release()
                return False
            
            # Get video properties
            fps = test_cap.get(cv2.CAP_PROP_FPS)
            width = int(test_cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(test_cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            total_frames = int(test_cap.get(cv2.CAP_PROP_FRAME_COUNT))
            
            test_cap.release()
            
            print(f"✅ Video validation successful!")
            print(f"   Properties: {width}x{height} @ {fps:.2f}fps, {total_frames} frames")
            
            return True
            
        except Exception as e:
            print(f"❌ Video validation failed: {e}")
            return False
    
    def _setup_video_writer(self, output_path, fps, width, height):
        """Setup video writer with codec fallback."""
        
        # Try different codecs in order of compatibility
        codecs_to_try = [
            ('X264', '.mp4'),    # Most compatible
            ('MJPG', '.avi'),    # Good for older systems
            ('XVID', '.avi'),    # Widely supported
            ('mp4v', '.mp4'),    # OpenCV default
            ('DIVX', '.avi'),    # Alternative
        ]
        
        for codec, ext in codecs_to_try:
            try:
                # Adjust output path extension if needed
                base_path = os.path.splitext(output_path)[0]
                test_output_path = base_path + ext
                
                fourcc = cv2.VideoWriter_fourcc(*codec)
                out = cv2.VideoWriter(test_output_path, fourcc, fps, (width, height))
                
                if out.isOpened():
                    print(f"✅ Video writer initialized with codec: {codec} (format: {ext})")
                    # Update the output path to match the successful format
                    if test_output_path != output_path:
                        print(f"📝 Output format changed to: {os.path.basename(test_output_path)}")
                    return out, test_output_path
                else:
                    out.release()
            except Exception as e:
                print(f"⚠️ Codec {codec} failed: {e}")
                continue
        
        print(f"❌ Error: Could not initialize video writer for any codec")
        return None, None
    
    def _annotate_frame(self, frame, frame_data, frame_count):
        """Annotate a single frame with detection results."""
        
        annotated_frame = frame.copy()
        
        # Check if frame has detection data
        if not frame_data:
            # No data available - add "no data" watermark
            return self._add_no_data_watermark(annotated_frame, frame_count)
        
        # Check if frame was processed
        if not frame_data.get('processed', False):
            # Frame was not processed - add watermark
            return self._add_not_processed_watermark(annotated_frame, frame_data)
        
        # Frame was processed - add detection results
        if frame_data.get('detection_success', False):
            # Successful detection
            annotated_frame = self._draw_successful_detection(annotated_frame, frame_data)
        else:
            # Failed detection
            annotated_frame = self._draw_failed_detection(annotated_frame, frame_data)
        
        # Add text overlay for all processed frames
        annotated_frame = self._add_angle_text(annotated_frame, frame_data)
        
        return annotated_frame
    
    def _draw_successful_detection(self, frame, frame_data):
        """Draw dots and lines for successful detection."""
        
        # Get center coordinates
        centers = self._get_center_coordinates(frame_data)
        red_center, green_center, blue_center = centers
        
        # Draw colored dots with outlines
        if red_center:
            cv2.circle(frame, red_center, 12, (0, 0, 255), -1)  # Red dot
            cv2.circle(frame, red_center, 14, (255, 255, 255), 2)  # White outline
            cv2.putText(frame, 'R', (red_center[0]-8, red_center[1]+5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        if green_center:
            cv2.circle(frame, green_center, 12, (0, 255, 0), -1)  # Green dot
            cv2.circle(frame, green_center, 14, (255, 255, 255), 2)  # White outline
            cv2.putText(frame, 'G', (green_center[0]-8, green_center[1]+5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        if blue_center:
            cv2.circle(frame, blue_center, 12, (255, 0, 0), -1)  # Blue dot
            cv2.circle(frame, blue_center, 14, (255, 255, 255), 2)  # White outline
            cv2.putText(frame, 'B', (blue_center[0]-8, blue_center[1]+5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Draw connecting lines
        if red_center and green_center:
            cv2.line(frame, red_center, green_center, (0, 255, 255), 4)  # Cyan line (disk)
            # Add arrow to show direction
            self._draw_arrow(frame, red_center, green_center, (0, 255, 255))
        
        if green_center and blue_center:
            cv2.line(frame, green_center, blue_center, (255, 0, 255), 4)  # Magenta line (rod)
            # Add arrow to show direction
            self._draw_arrow(frame, green_center, blue_center, (255, 0, 255))
        
        return frame
    
    def _draw_failed_detection(self, frame, frame_data):
        """Draw partial detection results for failed detections."""
        
        # Get center coordinates
        centers = self._get_center_coordinates(frame_data)
        red_center, green_center, blue_center = centers
        
        # Draw detected colors with gray outlines to indicate partial detection
        if red_center:
            cv2.circle(frame, red_center, 12, (0, 0, 255), -1)
            cv2.circle(frame, red_center, 14, (128, 128, 128), 2)  # Gray outline
            cv2.putText(frame, 'R', (red_center[0]-8, red_center[1]+5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (128, 128, 128), 2)
        
        if green_center:
            cv2.circle(frame, green_center, 12, (0, 255, 0), -1)
            cv2.circle(frame, green_center, 14, (128, 128, 128), 2)
            cv2.putText(frame, 'G', (green_center[0]-8, green_center[1]+5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (128, 128, 128), 2)
        
        if blue_center:
            cv2.circle(frame, blue_center, 12, (255, 0, 0), -1)
            cv2.circle(frame, blue_center, 14, (128, 128, 128), 2)
            cv2.putText(frame, 'B', (blue_center[0]-8, blue_center[1]+5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (128, 128, 128), 2)
        
        # Draw partial lines with dashed effect
        if red_center and green_center:
            self._draw_dashed_line(frame, red_center, green_center, (100, 100, 100))
        
        if green_center and blue_center:
            self._draw_dashed_line(frame, green_center, blue_center, (100, 100, 100))
        
        return frame
    
    def _get_center_coordinates(self, frame_data):
        """Extract center coordinates from frame data."""
        
        red_center = None
        green_center = None
        blue_center = None
        
        # Try to get coordinates from different possible column names
        coordinate_patterns = [
            ('red_center_x', 'red_center_y'),
            ('green_center_x', 'green_center_y'),
            ('blue_center_x', 'blue_center_y')
        ]
        
        colors = ['red', 'green', 'blue']
        centers = []
        
        for i, (x_col, y_col) in enumerate(coordinate_patterns):
            if x_col in frame_data and y_col in frame_data:
                x = frame_data[x_col]
                y = frame_data[y_col]
                if pd.notna(x) and pd.notna(y):
                    centers.append((int(x), int(y)))
                else:
                    centers.append(None)
            else:
                centers.append(None)
        
        return centers
    
    def _draw_arrow(self, frame, start_point, end_point, color):
        """Draw arrow at the end of a line."""
        
        # Calculate arrow direction
        dx = end_point[0] - start_point[0]
        dy = end_point[1] - start_point[1]
        
        # Calculate arrow length and angle
        length = np.sqrt(dx*dx + dy*dy)
        if length == 0:
            return
        
        angle = np.arctan2(dy, dx)
        
        # Arrow parameters
        arrow_length = 15
        arrow_angle = 0.5
        
        # Calculate arrow points
        x1 = int(end_point[0] - arrow_length * np.cos(angle - arrow_angle))
        y1 = int(end_point[1] - arrow_length * np.sin(angle - arrow_angle))
        x2 = int(end_point[0] - arrow_length * np.cos(angle + arrow_angle))
        y2 = int(end_point[1] - arrow_length * np.sin(angle + arrow_angle))
        
        # Draw arrow
        cv2.line(frame, end_point, (x1, y1), color, 3)
        cv2.line(frame, end_point, (x2, y2), color, 3)
    
    def _draw_dashed_line(self, frame, start_point, end_point, color):
        """Draw dashed line between two points."""
        
        # Calculate line parameters
        dx = end_point[0] - start_point[0]
        dy = end_point[1] - start_point[1]
        length = np.sqrt(dx*dx + dy*dy)
        
        if length == 0:
            return
        
        # Number of dashes
        num_dashes = int(length // 10)
        
        for i in range(0, num_dashes, 2):  # Every other dash
            start_ratio = i / num_dashes
            end_ratio = min((i + 1) / num_dashes, 1.0)
            
            dash_start = (
                int(start_point[0] + dx * start_ratio),
                int(start_point[1] + dy * start_ratio)
            )
            dash_end = (
                int(start_point[0] + dx * end_ratio),
                int(start_point[1] + dy * end_ratio)
            )
            
            cv2.line(frame, dash_start, dash_end, color, 2)
    
    def _add_angle_text(self, frame, frame_data):
        """Add angle text overlay in the upper left corner."""
        
        # Create semi-transparent background for text
        overlay = frame.copy()
        
        # Determine text content and styling based on detection success
        if frame_data.get('detection_success', False):
            disk_angle = frame_data.get('disk_angle', 0)
            rod_angle = frame_data.get('rod_angle', 0)
            
            text_lines = [
                f"Frame: {frame_data.get('frame_id', 0)}",
                f"Disk: {disk_angle:.1f}°",
                f"Rod: {rod_angle:.1f}°",
                f"Status: SUCCESS"
            ]
            text_color = (0, 0, 0)  # Black text
            bg_color = (0, 255, 0)  # Green background
        else:
            failure_reason = frame_data.get('failure_reason', 'Unknown')
            colors_detected = frame_data.get('colors_detected', 0)
            
            text_lines = [
                f"Frame: {frame_data.get('frame_id', 0)}",
                f"Status: FAILED",
                f"Reason: {failure_reason[:20]}",
                f"Colors: {colors_detected}/3"
            ]
            text_color = (255, 255, 255)  # White text
            bg_color = (0, 0, 180)  # Dark red background
        
        # Calculate text dimensions
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.6
        thickness = 2
        line_height = 25
        
        max_width = 0
        for line in text_lines:
            (w, h), _ = cv2.getTextSize(line, font, font_scale, thickness)
            max_width = max(max_width, w)
        
        # Draw background rectangle
        bg_height = len(text_lines) * line_height + 15
        cv2.rectangle(overlay, (10, 10), (max_width + 25, bg_height), bg_color, -1)
        
        # Add transparency
        alpha = 0.8
        frame = cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0)
        
        # Draw text lines
        for i, line in enumerate(text_lines):
            y = 35 + i * line_height
            cv2.putText(frame, line, (20, y), font, font_scale, text_color, thickness)
        
        return frame
    
    def _add_not_processed_watermark(self, frame, frame_data):
        """Add 'NOT PROCESSED' watermark for unprocessed frames."""
        
        # Get frame dimensions
        height, width = frame.shape[:2]
        
        # Add semi-transparent overlay
        overlay = frame.copy()
        
        # Frame number in corner
        frame_id = frame_data.get('frame_id', 0)
        cv2.rectangle(overlay, (10, 10), (200, 50), (200, 200, 200), -1)
        cv2.putText(overlay, f"Frame: {frame_id}", (20, 35), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
        
        # Large watermark in center
        watermark_text = "NOT PROCESSED"
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 2.5
        thickness = 4
        
        # Get text size
        (text_width, text_height), _ = cv2.getTextSize(watermark_text, font, font_scale, thickness)
        
        # Calculate position (center of frame)
        x = (width - text_width) // 2
        y = (height + text_height) // 2
        
        # Draw text with background
        cv2.rectangle(overlay, (x-20, y-text_height-15), (x+text_width+20, y+15), (100, 100, 100), -1)
        cv2.putText(overlay, watermark_text, (x, y), font, font_scale, (255, 255, 255), thickness)
        
        # Skip reason if available
        skip_reason = frame_data.get('skip_reason', '')
        if skip_reason:
            reason_text = f"Reason: {skip_reason[:40]}"
            cv2.putText(overlay, reason_text, (x, y + 50), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 200), 2)
        
        # Blend with original frame
        alpha = 0.7
        frame = cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0)
        
        return frame
    
    def _add_no_data_watermark(self, frame, frame_count):
        """Add 'NO DATA' watermark for frames without detection data."""
        
        # Get frame dimensions
        height, width = frame.shape[:2]
        
        # Add semi-transparent overlay
        overlay = frame.copy()
        
        # Frame number in corner
        cv2.rectangle(overlay, (10, 10), (200, 50), (200, 200, 200), -1)
        cv2.putText(overlay, f"Frame: {frame_count}", (20, 35), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
        
        # Large watermark in center
        watermark_text = "NO DATA"
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 3.0
        thickness = 5
        
        # Get text size
        (text_width, text_height), _ = cv2.getTextSize(watermark_text, font, font_scale, thickness)
        
        # Calculate position (center of frame)
        x = (width - text_width) // 2
        y = (height + text_height) // 2
        
        # Draw text with background
        cv2.rectangle(overlay, (x-20, y-text_height-15), (x+text_width+20, y+15), (50, 50, 50), -1)
        cv2.putText(overlay, watermark_text, (x, y), font, font_scale, (255, 255, 255), thickness)
        
        # Blend with original frame
        alpha = 0.6
        frame = cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0)
        
        return frame
    
    def list_csv_files(self, directory):
        """List all CSV files in a directory that look like detection results."""
        
        if not os.path.exists(directory):
            print(f"Directory not found: {directory}")
            return []
        
        csv_files = []
        for filename in os.listdir(directory):
            if filename.endswith('.csv') and ('frame' in filename.lower() or 'detection' in filename.lower()):
                csv_files.append(os.path.join(directory, filename))
        
        return sorted(csv_files)


def main():
    """Main function with command line interface."""
    
    parser = argparse.ArgumentParser(
        description="Create annotated videos from pendulum detection CSV results",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic usage
  python video_annotator.py video.mp4 detections.csv
  
  # Specify output path
  python video_annotator.py video.mp4 detections.csv --output annotated_video.mp4
  
  # List available CSV files
  python video_annotator.py --list-csv /path/to/results/
  
  # Quiet mode
  python video_annotator.py video.mp4 detections.csv --quiet
        """
    )
    
    parser.add_argument('video_path', nargs='?', help='Path to input video file')
    parser.add_argument('csv_path', nargs='?', help='Path to detection results CSV file')
    parser.add_argument('--output', '-o', help='Output path for annotated video')
    parser.add_argument('--quiet', '-q', action='store_true', help='Suppress progress output')
    parser.add_argument('--list-csv', help='List CSV files in specified directory')
    
    args = parser.parse_args()
    
    annotator = VideoAnnotator()
    
    # Handle list CSV files option
    if args.list_csv:
        csv_files = annotator.list_csv_files(args.list_csv)
        if csv_files:
            print(f"📊 Found {len(csv_files)} CSV files in {args.list_csv}:")
            for i, csv_file in enumerate(csv_files, 1):
                print(f"  {i}. {os.path.basename(csv_file)}")
        else:
            print(f"📊 No CSV files found in {args.list_csv}")
        return 0
    
    # Check required arguments
    if not args.video_path or not args.csv_path:
        parser.print_help()
        return 1
    
    # Create annotated video
    try:
        output_path = annotator.create_annotated_video(
            args.video_path, 
            args.csv_path, 
            args.output,
            not args.quiet
        )
        
        if output_path:
            print(f"\n🎉 Success! Annotated video created at: {output_path}")
            return 0
        else:
            print(f"\n❌ Failed to create annotated video")
            return 1
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return 1


    def check_video_playback_options(self, video_path):
        """Check what video playback options are available on the system."""
        
        print(f"\n🔍 Checking video playback options for: {os.path.basename(video_path)}")
        
        # Check if video file exists and get info
        if not os.path.exists(video_path):
            print(f"❌ Video file not found: {video_path}")
            return
        
        file_size = os.path.getsize(video_path) / 1024 / 1024
        print(f"📊 File size: {file_size:.2f} MB")
        
        # Check available video players
        players_to_check = [
            ('vlc', 'VLC Media Player'),
            ('omxplayer', 'OMXPlayer (Raspberry Pi)'),
            ('mpv', 'MPV Player'),
            ('mplayer', 'MPlayer'),
            ('totem', 'Totem (GNOME)'),
            ('firefox', 'Firefox Browser'),
            ('chromium-browser', 'Chromium Browser'),
        ]
        
        available_players = []
        
        for cmd, name in players_to_check:
            try:
                import subprocess
                result = subprocess.run(['which', cmd], capture_output=True, text=True)
                if result.returncode == 0:
                    available_players.append((cmd, name))
            except:
                pass
        
        if available_players:
            print(f"✅ Available video players:")
            for cmd, name in available_players:
                print(f"   • {name}: {cmd} {video_path}")
        else:
            print(f"❌ No common video players found")
            print(f"💡 Install VLC: sudo apt install vlc")
        
        # Check Python video capabilities
        try:
            import cv2
            cap = cv2.VideoCapture(video_path)
            if cap.isOpened():
                print(f"✅ OpenCV can read the video")
                cap.release()
            else:
                print(f"❌ OpenCV cannot read the video")
        except:
            print(f"❌ OpenCV not available")
        
        # Provide conversion suggestions
        print(f"\n🔧 Conversion options:")
        print(f"   • Convert to different format:")
        print(f"     ffmpeg -i {video_path} -c:v libx264 -c:a aac output.mp4")
        print(f"   • Reduce quality for compatibility:")
        print(f"     ffmpeg -i {video_path} -vf scale=320:240 -r 30 small.mp4")
        print(f"   • Extract frames as images:")
        print(f"     ffmpeg -i {video_path} -vf fps=1 frame_%04d.png")


if __name__ == "__main__":
    # For standalone usage without command line arguments
    if len(os.sys.argv) == 1:
        print("🎬 Video Annotator - Standalone Mode")
        print("=" * 50)
        
        # Example usage - modify these paths as needed
        video_path = "stephan/Input/100FPS.mp4"
        csv_path = "stephan/detection_results/all_frames_100FPS_20250718_175701.csv"  # Updated with actual filename
        
        # Check if files exist
        if not os.path.exists(video_path):
            print(f"❌ Video file not found: {video_path}")
            print("Please update the video_path variable in the script")
        elif not os.path.exists(csv_path):
            print(f"❌ CSV file not found: {csv_path}")
            print("Please update the csv_path variable in the script")
            
            # Try to find CSV files in the directory
            csv_dir = os.path.dirname(csv_path)
            if os.path.exists(csv_dir):
                annotator = VideoAnnotator()
                csv_files = annotator.list_csv_files(csv_dir)
                if csv_files:
                    print(f"\n📊 Available CSV files in {csv_dir}:")
                    for i, csv_file in enumerate(csv_files, 1):
                        print(f"  {i}. {os.path.basename(csv_file)}")
                    print(f"\nUpdate csv_path to use one of these files")
        else:
            # Create annotated video
            annotator = VideoAnnotator()
            output_path = annotator.create_annotated_video(video_path, csv_path)
            
            if output_path:
                print(f"\n🎉 Success! Annotated video created at: {output_path}")
                
            else:
                print(f"\n❌ Failed to create annotated video")
                print(f"💡 Try installing additional video codecs:")
                print(f"   sudo apt install libavcodec-extra")
    else:
        # Use command line interface
        exit(main())