import cv2
import numpy as np
import pandas as pd
import time
import os
from datetime import datetime


class PendulumDetector:
    """Simplified pendulum detection pipeline extracted from the original vision system."""
    
    def __init__(self):
        # Color detection parameters (HSV ranges)
        self.color_ranges = {
            'red': {
                'lower1': np.array([0, 120, 70]),
                'upper1': np.array([10, 255, 255]),
                'lower2': np.array([170, 120, 70]),
                'upper2': np.array([180, 255, 255])
            },
            'green': {
                'lower': np.array([40, 120, 70]),
                'upper': np.array([80, 255, 255])
            },
            'blue': {
                'lower': np.array([100, 120, 70]),
                'upper': np.array([130, 255, 255])
            }
        }
    
    def detect_frame(self, frame):
        """
        Detect pendulum angles from a single frame.
        
        Args:
            frame: OpenCV image frame
            
        Returns:
            dict: Contains disk_angle, rod_angle, detection_success, failure_reason, and center coordinates
        """
        start_time = time.time()
        
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        
        # Find color blobs
        red_center = self._find_color_blob(hsv, 'red')
        green_center = self._find_color_blob(hsv, 'green')
        blue_center = self._find_color_blob(hsv, 'blue')
        
        # Calculate angles if all colors are detected
        disk_angle = 0
        rod_angle = 0
        detection_success = False
        failure_reason = "Unknown"
        
        # Determine detection status and failure reason
        colors_detected = []
        colors_missing = []
        
        if red_center:
            colors_detected.append('red')
        else:
            colors_missing.append('red')
            
        if green_center:
            colors_detected.append('green')
        else:
            colors_missing.append('green')
            
        if blue_center:
            colors_detected.append('blue')
        else:
            colors_missing.append('blue')
        
        if red_center and green_center and blue_center:
            # All colors detected - successful detection
            disk_angle = self._calculate_angle(red_center, green_center)
            rod_angle = self._calculate_angle(green_center, blue_center) - disk_angle
            detection_success = True
            failure_reason = "Success"
        else:
            # Partial or no detection
            if len(colors_detected) == 0:
                failure_reason = "No color blobs detected"
            elif len(colors_detected) == 1:
                failure_reason = f"Only {colors_detected[0]} detected, missing {', '.join(colors_missing)}"
            elif len(colors_detected) == 2:
                failure_reason = f"Missing {colors_missing[0]} blob"
            else:
                failure_reason = "Partial detection"
        
        detection_time = time.time() - start_time
        
        return {
            'disk_angle': disk_angle,
            'rod_angle': rod_angle,
            'detection_success': detection_success,
            'failure_reason': failure_reason,
            'detection_time': detection_time,
            'red_center': red_center,
            'green_center': green_center,
            'blue_center': blue_center,
            'colors_detected': len(colors_detected),
            'colors_detected_list': colors_detected,
            'colors_missing_list': colors_missing
        }
    
    def _find_color_blob(self, hsv, color):
        """Find the center of a color blob."""
        if color == 'red':
            # Red wraps around in HSV, so we need two ranges
            mask1 = cv2.inRange(hsv, self.color_ranges['red']['lower1'], 
                               self.color_ranges['red']['upper1'])
            mask2 = cv2.inRange(hsv, self.color_ranges['red']['lower2'], 
                               self.color_ranges['red']['upper2'])
            mask = cv2.bitwise_or(mask1, mask2)
        else:
            mask = cv2.inRange(hsv, self.color_ranges[color]['lower'], 
                              self.color_ranges[color]['upper'])
        
        # Find contours
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if contours:
            # Find the largest contour
            largest_contour = max(contours, key=cv2.contourArea)
            
            # Filter by minimum area
            if cv2.contourArea(largest_contour) > 50:  # Minimum blob size
                # Calculate centroid
                M = cv2.moments(largest_contour)
                if M["m00"] != 0:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    return (cx, cy)
        
        return None
    
    def _calculate_angle(self, point1, point2):
        """Calculate angle between two points in degrees."""
        dx = point2[0] - point1[0]
        dy = point2[1] - point1[1]
        angle = np.arctan2(dy, dx) * 180 / np.pi
        angle = -angle - 90
        if angle < 0:
            angle += 360
        return angle
        # angle -= 90  # Adjust to match pendulum orientation
        # return angle % 360


class VideoProcessor:
    """Handles video reading and frame timing to mimic real-time processing."""
    
    def __init__(self, video_path):
        self.video_path = video_path
        self.cap = None
        self.fps = None
        self.frame_interval = None
        self.total_frames = None
        self.all_frames = []  # Store all frames for processing
        
    def open_video(self):
        """Open video file and load all frames."""
        self.cap = cv2.VideoCapture(self.video_path)
        
        if not self.cap.isOpened():
            raise ValueError(f"Could not open video file: {self.video_path}")
        
        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.frame_interval = 1.0 / self.fps  # Time between frames in seconds
        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        print(f"Video opened: {self.video_path}")
        print(f"FPS: {self.fps:.2f}")
        print(f"Frame interval: {self.frame_interval*1000:.2f}ms")
        print(f"Total frames: {self.total_frames}")
        print(f"Duration: {self.total_frames/self.fps:.2f}s")
        
        # Load all frames
        print("Loading all frames into memory...")
        frame_count = 0
        while True:
            ret, frame = self.cap.read()
            if not ret:
                break
            frame_count += 1
            self.all_frames.append({
                'frame_id': frame_count,
                'frame': frame,
                'timestamp': frame_count / self.fps
            })
            
            if frame_count % 100 == 0:
                print(f"  Loaded {frame_count}/{self.total_frames} frames...")
        
        print(f"All {len(self.all_frames)} frames loaded!")
    
    def simulate_realtime_processing(self):
        """Simulate real-time processing with proper frame skipping."""
        current_frame_idx = 0
        processing_start_time = time.time()
        
        while current_frame_idx < len(self.all_frames):
            # Calculate what frame we should be at in real-time
            elapsed_time = time.time() - processing_start_time
            expected_frame_idx = int(elapsed_time * self.fps)
            
            # Skip to the most recent frame if we're behind
            if expected_frame_idx > current_frame_idx:
                current_frame_idx = min(expected_frame_idx, len(self.all_frames) - 1)
            
            if current_frame_idx >= len(self.all_frames):
                break
                
            frame_data = self.all_frames[current_frame_idx]
            
            yield frame_data['frame_id'], frame_data['frame'], time.time()
            
            current_frame_idx += 1
    
    def close(self):
        """Close video capture."""
        if self.cap:
            self.cap.release()


def create_complete_frame_list(total_frames, fps):
    """Create a complete list of all video frames with default values."""
    frame_list = []
    for frame_id in range(1, total_frames + 1):
        frame_list.append({
            'frame_id': frame_id,
            'timestamp_video': (frame_id - 1) / fps,  # Video timestamp
            'timestamp_processed': None,  # When it was actually processed
            'processed': False,
            'disk_angle': 0,
            'rod_angle': 0,
            'detection_success': False,
            'failure_reason': 'Not processed',
            'detection_time_ms': 0,
            'colors_detected': 0,
            'red_detected': False,
            'green_detected': False,
            'blue_detected': False,
            'skip_reason': None
        })
    return frame_list


def process_video(video_path, output_dir="detection_results", show_progress=True):
    """
    Main function to process video and detect pendulum angles with proper frame skipping.
    
    Args:
        video_path: Path to the video file
        output_dir: Directory to save results
        show_progress: Whether to show processing progress
    """
    
    # Create output directory
    os.makedirs(output_dir, exist_ok=True)
    
    # Initialize components
    detector = PendulumDetector()
    video_processor = VideoProcessor(video_path)
    
    try:
        # Open video and load frames
        video_processor.open_video()
        
        # Create complete frame list
        all_frames_data = create_complete_frame_list(video_processor.total_frames, video_processor.fps)
        
        # Processing variables
        frames_processed = 0
        last_processed_frame_id = 0
        
        print(f"\nStarting real-time simulation processing...")
        print(f"Target frame interval: {video_processor.frame_interval*1000:.2f}ms")
        
        # Process frames with real-time simulation
        for frame_id, frame, current_time in video_processor.simulate_realtime_processing():
            
            # Mark skipped frames
            for skipped_id in range(last_processed_frame_id + 1, frame_id):
                if skipped_id <= len(all_frames_data):
                    all_frames_data[skipped_id - 1]['skip_reason'] = 'Skipped due to processing delay'
            
            # Process current frame
            detection_start = time.time()
            detection_result = detector.detect_frame(frame)
            frames_processed += 1
            last_processed_frame_id = frame_id
            
            # Update frame data
            frame_data = all_frames_data[frame_id - 1]
            frame_data.update({
                'timestamp_processed': current_time,
                'processed': True,
                'disk_angle': detection_result['disk_angle'],
                'rod_angle': detection_result['rod_angle'],
                'detection_success': detection_result['detection_success'],
                'failure_reason': detection_result['failure_reason'],
                'detection_time_ms': detection_result['detection_time'] * 1000,
                'colors_detected': detection_result['colors_detected'],
                'red_detected': detection_result['red_center'] is not None,
                'green_detected': detection_result['green_center'] is not None,
                'blue_detected': detection_result['blue_center'] is not None,
                'skip_reason': None
            })
            
            # Progress reporting
            if show_progress and frames_processed % 10 == 0:  # Every 10 processed frames
                progress = (frame_id / video_processor.total_frames) * 100
                avg_detection_time = detection_result['detection_time'] * 1000
                successful_so_far = sum(1 for f in all_frames_data if f['detection_success'])
                processed_so_far = sum(1 for f in all_frames_data if f['processed'])
                
                print(f"Progress: {progress:.1f}% | "
                      f"Frame {frame_id}/{video_processor.total_frames} | "
                      f"Processed: {processed_so_far} | "
                      f"Detection: {avg_detection_time:.1f}ms | "
                      f"Success: {successful_so_far}/{processed_so_far} | "
                      f"Reason: {detection_result['failure_reason']}")
            
            # Show timing info for slow detections
            if detection_result['detection_time'] > video_processor.frame_interval:
                expected_skips = int(detection_result['detection_time'] / video_processor.frame_interval)
                if show_progress and expected_skips > 1:
                    print(f"  └─ Detection took {detection_result['detection_time']*1000:.1f}ms, "
                          f"will skip ~{expected_skips} frames to catch up")
        
        # Mark remaining frames as not processed
        for remaining_id in range(last_processed_frame_id + 1, len(all_frames_data) + 1):
            if remaining_id <= len(all_frames_data):
                all_frames_data[remaining_id - 1]['skip_reason'] = 'Video ended before processing'
        
        # Create DataFrames
        complete_df = pd.DataFrame(all_frames_data)
        processed_only_df = complete_df[complete_df['processed'] == True].copy()
        
        # Calculate statistics
        frames_skipped_timing = len(complete_df[complete_df['skip_reason'] == 'Skipped due to processing delay'])
        frames_not_processed = len(complete_df[complete_df['processed'] == False])
        successful_detections = complete_df['detection_success'].sum()
        
        # Failure analysis (only for processed frames)
        failure_counts = {}
        for _, row in complete_df[complete_df['processed'] == True].iterrows():
            if not row['detection_success']:
                reason = row['failure_reason']
                failure_counts[reason] = failure_counts.get(reason, 0) + 1
        
        processing_stats = {
            'total_video_frames': video_processor.total_frames,
            'frames_processed': frames_processed,
            'frames_not_processed': frames_not_processed,
            'frames_skipped_timing': frames_skipped_timing,
            'processing_percentage': (frames_processed / video_processor.total_frames) * 100,
            'successful_detections': successful_detections,
            'failed_detections': frames_processed - successful_detections,
            'success_rate_of_processed': (successful_detections / frames_processed) * 100 if frames_processed > 0 else 0,
            'success_rate_overall': (successful_detections / video_processor.total_frames) * 100,
            'avg_detection_time_ms': processed_only_df['detection_time_ms'].mean() if len(processed_only_df) > 0 else 0,
            'max_detection_time_ms': processed_only_df['detection_time_ms'].max() if len(processed_only_df) > 0 else 0,
            'target_frame_interval_ms': video_processor.frame_interval * 1000,
            'failure_reasons': failure_counts
        }
        
        # Print results
        print_results(complete_df, processed_only_df, processing_stats)
        
        # Save results
        save_results(complete_df, processed_only_df, processing_stats, output_dir, video_path)
        
        return complete_df, processing_stats
        
    finally:
        video_processor.close()


def print_results(complete_df, processed_df, stats):
    """Print nicely formatted results."""
    print("\n" + "="*80)
    print("🎯 PENDULUM DETECTION RESULTS")
    print("="*80)
    
    print(f"\n📊 Processing Statistics:")
    print(f"  • Total video frames:       {stats['total_video_frames']:,}")
    print(f"  • Frames processed:         {stats['frames_processed']:,}/{stats['total_video_frames']:,} ({stats['processing_percentage']:.1f}%)")
    print(f"  • Frames not processed:     {stats['frames_not_processed']:,}/{stats['total_video_frames']:,}")
    print(f"  • Frames skipped (timing):  {stats['frames_skipped_timing']:,}")
    
    print(f"\n🎯 Detection Results (processed frames only):")
    print(f"  • Successful detections:    {stats['successful_detections']:,}/{stats['frames_processed']:,} ({stats['success_rate_of_processed']:.1f}%)")
    print(f"  • Failed detections:        {stats['failed_detections']:,}/{stats['frames_processed']:,}")
    print(f"  • Overall success rate:     {stats['success_rate_overall']:.1f}% of all video frames")
    
    print(f"\n❌ Failure Analysis (processed frames only):")
    if stats['failure_reasons']:
        for reason, count in sorted(stats['failure_reasons'].items(), key=lambda x: x[1], reverse=True):
            percentage = (count / stats['frames_processed']) * 100
            print(f"  • {reason}: {count:,} ({percentage:.1f}%)")
    else:
        print("  • No failures in processed frames!")
    
    print(f"\n⏱️ Timing Performance:")
    print(f"  • Target frame interval:    {stats['target_frame_interval_ms']:.1f}ms")
    if stats['frames_processed'] > 0:
        print(f"  • Avg detection time:       {stats['avg_detection_time_ms']:.1f}ms")
        print(f"  • Max detection time:       {stats['max_detection_time_ms']:.1f}ms")
        real_time_ratio = stats['avg_detection_time_ms'] / stats['target_frame_interval_ms']
        print(f"  • Real-time performance:    {real_time_ratio:.2f}x")
        
        if real_time_ratio > 1:
            print(f"    └─ Detection is {real_time_ratio:.1f}x slower than real-time")
        else:
            print(f"    └─ Detection is fast enough for real-time processing")
    else:
        print("  • No timing data available (no frames processed)")
    
    if len(processed_df) > 0:
        successful_df = processed_df[processed_df['detection_success'] == True]
        if len(successful_df) > 0:
            print(f"\n📐 Angle Statistics (successful detections only):")
            print(f"  • Disk angle - Mean:        {successful_df['disk_angle'].mean():.1f}°")
            print(f"  • Disk angle - Std:         {successful_df['disk_angle'].std():.1f}°")
            print(f"  • Disk angle - Range:       {successful_df['disk_angle'].min():.1f}° - {successful_df['disk_angle'].max():.1f}°")
            print(f"  • Rod angle - Mean:         {successful_df['rod_angle'].mean():.1f}°")
            print(f"  • Rod angle - Std:          {successful_df['rod_angle'].std():.1f}°")
            print(f"  • Rod angle - Range:        {successful_df['rod_angle'].min():.1f}° - {successful_df['rod_angle'].max():.1f}°")
            
            print(f"\n🎨 Color Detection Statistics:")
            print(f"  • Red detected:             {successful_df['red_detected'].sum():,}/{len(processed_df):,} processed frames")
            print(f"  • Green detected:           {successful_df['green_detected'].sum():,}/{len(processed_df):,} processed frames")
            print(f"  • Blue detected:            {successful_df['blue_detected'].sum():,}/{len(processed_df):,} processed frames")
            
            # Color combination analysis for processed frames
            print(f"\n🔍 Color Detection Analysis (processed frames only):")
            color_combinations = processed_df.groupby(['red_detected', 'green_detected', 'blue_detected']).size()
            for combo, count in color_combinations.items():
                red, green, blue = combo
                colors = []
                if red: colors.append('Red')
                if green: colors.append('Green') 
                if blue: colors.append('Blue')
                combo_str = '+'.join(colors) if colors else 'None'
                percentage = (count / len(processed_df)) * 100
                print(f"    • {combo_str}: {count:,} frames ({percentage:.1f}%)")
        
        print(f"\n📋 Sample Data (first 5 successful detections):")
        sample_df = successful_df.head()
        if len(sample_df) > 0:
            print(sample_df[['frame_id', 'disk_angle', 'rod_angle', 'detection_time_ms', 'failure_reason']].round(2))
        else:
            print("    No successful detections to display")
    
    # Frame processing summary
    print(f"\n📑 Frame Processing Summary:")
    skip_summary = complete_df['skip_reason'].value_counts()
    processed_count = len(complete_df[complete_df['processed'] == True])
    print(f"  • Processed frames:         {processed_count:,}")
    for reason, count in skip_summary.items():
        if pd.notna(reason):
            print(f"  • {reason}: {count:,}")
    
    print("\n" + "="*80)


def save_results(complete_df, processed_df, stats, output_dir, video_path):
    """Save results to files."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    video_name = os.path.splitext(os.path.basename(video_path))[0]
    
    # Save complete frame list
    complete_csv_path = os.path.join(output_dir, f"all_frames_{video_name}_{timestamp}.csv")
    # Transform the angles into radians for consistency
    complete_df['disk_angle'] = np.deg2rad(complete_df['disk_angle'])
    complete_df['rod_angle'] = np.deg2rad(complete_df['rod_angle'])
    complete_df.to_csv(complete_csv_path, index=False)
    
    # Save processed frames only
    processed_csv_path = os.path.join(output_dir, f"processed_frames_{video_name}_{timestamp}.csv")
    # Transform the angles into radians for consistency
    processed_df['disk_angle'] = np.deg2rad(processed_df['disk_angle'])
    processed_df['rod_angle'] = np.deg2rad(processed_df['rod_angle'])
    processed_df.to_csv(processed_csv_path, index=False)
    
    # Save statistics
    stats_path = os.path.join(output_dir, f"detection_stats_{video_name}_{timestamp}.txt")
    with open(stats_path, 'w') as f:
        f.write("Pendulum Detection Statistics\n")
        f.write("="*50 + "\n\n")
        f.write(f"Video: {video_path}\n")
        f.write(f"Processed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        for key, value in stats.items():
            f.write(f"{key}: {value}\n")
    
    print(f"\n💾 Results saved:")
    print(f"  • Complete frame list: {complete_csv_path}")
    print(f"  • Processed frames only: {processed_csv_path}")
    print(f"  • Statistics: {stats_path}")


def main():
    """Main function with hardcoded paths."""
    video_path = "stephan/Input/100FPS.mp4"
    output_path = "stephan/detection_results"
    show_progress = True
   
    if not os.path.exists(video_path):
        print(f"Error: Video file not found: {video_path}")
        return 1
   
    try:
        df, stats = process_video(video_path, output_path, show_progress)
        return 0
    except Exception as e:
        print(f"Error processing video: {e}")
        return 1


if __name__ == "__main__":
    main()