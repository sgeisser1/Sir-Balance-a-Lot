#!/usr/bin/env python3
"""
Raspberry Pi 5 Camera Test Script - Pure picamera2 version
Tests image capture, high-speed video recording, and raw frame rate analysis
Camera Module 3 Wide Angle compatible
"""

import os
import time
from datetime import datetime
from picamera2 import Picamera2
from picamera2.encoders import H264Encoder
from picamera2.outputs import FileOutput
import numpy as np

def create_output_folder():
    """Create test_output folder if it doesn't exist"""
    folder_path = "stephan/rpi5/test_output"
    if not os.path.exists(folder_path):
        os.makedirs(folder_path)
        print(f"Created folder: {folder_path}")
    return folder_path

def capture_image(picam2, output_folder):
    """Capture a high-resolution image using picamera2"""
    print("Capturing high-resolution image...")
    
    # Switch to still configuration for best image quality
    still_config = picam2.create_still_configuration(main={"size": (1920, 1080)})
    picam2.stop()
    picam2.configure(still_config)
    picam2.start()
    time.sleep(1)  # Let camera adjust
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    image_filename = f"{output_folder}/test_image_{timestamp}.jpg"
    
    # Capture and save image
    picam2.capture_file(image_filename)
    print(f"Image saved: {image_filename}")
    
    return image_filename

def capture_high_speed_video(picam2, output_folder, duration_seconds=2, target_fps=100):
    """Capture high-speed video using picamera2's native recording"""
    print(f"Capturing {target_fps} FPS video for {duration_seconds} seconds...")
    
    # Configure for high-speed video
    video_config = picam2.create_video_configuration(
        main={"size": (1280, 720)},  # Good balance of quality vs speed
        controls={"FrameRate": target_fps}
    )
    
    picam2.stop()
    picam2.configure(video_config)
    picam2.start()
    time.sleep(1)  # Camera adjustment time
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    h264_filename = f"{output_folder}/test_video_{timestamp}_{target_fps}fps.h264"
    mp4_filename = f"{output_folder}/test_video_{timestamp}_{target_fps}fps.mp4"
    
    # Create H264 encoder with high bitrate for quality
    encoder = H264Encoder(bitrate=15000000)  # 15 Mbps for high quality
    
    try:
        # Start recording
        print(f"Recording started at {target_fps} FPS...")
        start_time = time.time()
        picam2.start_recording(encoder, h264_filename)
        
        # Record for specified duration with progress
        for i in range(duration_seconds):
            time.sleep(1)
            print(f"Recording... {i+1}/{duration_seconds}s")
        
        # Stop recording
        picam2.stop_recording()
        actual_duration = time.time() - start_time
        
        print(f"Recording completed in {actual_duration:.2f}s")
        print(f"Raw H264 file: {h264_filename}")
        
        # Get file size
        file_size = os.path.getsize(h264_filename)
        print(f"File size: {file_size / (1024*1024):.1f} MB")
        
        # Try to convert to MP4 using ffmpeg
        try:
            import subprocess
            print("Converting H264 to MP4...")
            
            result = subprocess.run([
                'ffmpeg', '-i', h264_filename, 
                '-c', 'copy',  # Copy without re-encoding
                mp4_filename, 
                '-y'  # Overwrite if exists
            ], capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                print(f"MP4 video saved: {mp4_filename}")
                # Keep both files for comparison
                return mp4_filename
            else:
                print("FFmpeg conversion failed. H264 file available.")
                print("Install ffmpeg with: sudo apt install ffmpeg")
                return h264_filename
                
        except (subprocess.TimeoutExpired, FileNotFoundError, ImportError):
            print("FFmpeg not available. H264 file saved.")
            print("Install ffmpeg with: sudo apt install ffmpeg")
            return h264_filename
            
    except Exception as e:
        print(f"Error during video recording: {e}")
        return None

def speed_test_raw_frames(picam2, test_duration=5):
    """Test raw frame capture speed for analysis purposes"""
    print(f"Starting raw frame speed test for {test_duration} seconds...")
    print("This simulates real-time frame analysis performance")
    
    # Configure for maximum frame rate
    speed_config = picam2.create_preview_configuration(
        main={"format": "RGB888", "size": (640, 480)},  # Good balance for analysis
        controls={"FrameRate": 120}  # Try for maximum FPS
    )
    
    picam2.stop()
    picam2.configure(speed_config)
    picam2.start()
    time.sleep(1)  # Camera setup time
    
    frame_count = 0
    start_time = time.time()
    last_print_time = start_time
    
    print("Frame capture test running...")
    print("This test simulates continuous frame analysis...")
    
    try:
        while (time.time() - start_time) < test_duration:
            # Capture frame as numpy array (fastest method)
            frame = picam2.capture_array()
            
            # Simulate some basic analysis (like color detection)
            # This represents typical real-time processing
            frame_mean = np.mean(frame)  # Simple analysis
            red_pixels = np.sum(frame[:,:,0] > 150)  # Red detection example
            
            frame_count += 1
            
            # Print progress every second
            current_time = time.time()
            if current_time - last_print_time >= 1.0:
                elapsed = current_time - start_time
                current_fps = frame_count / elapsed
                print(f"  {elapsed:.1f}s - Current FPS: {current_fps:.1f}")
                last_print_time = current_time
    
    except KeyboardInterrupt:
        print("Speed test interrupted")
    
    except Exception as e:
        print(f"Error during speed test: {e}")
    
    finally:
        total_time = time.time() - start_time
        average_fps = frame_count / total_time
        
        print(f"\n=== Speed Test Results ===")
        print(f"Total frames captured: {frame_count}")
        print(f"Total time: {total_time:.2f} seconds")
        print(f"Average FPS: {average_fps:.1f}")
        print(f"Frame interval: {1000/average_fps:.1f} ms")
        
        # Performance analysis
        if average_fps >= 60:
            print("✅ Excellent performance for real-time analysis!")
        elif average_fps >= 30:
            print("✅ Good performance for most real-time applications")
        elif average_fps >= 15:
            print("⚠️  Moderate performance - may need optimization")
        else:
            print("❌ Low performance - consider reducing resolution")
        
        return {
            'frames': frame_count,
            'duration': total_time,
            'fps': average_fps
        }

def benchmark_different_resolutions(picam2):
    """Quick benchmark of different resolutions for frame analysis"""
    print("\n=== Resolution Benchmark ===")
    print("Testing different resolutions for optimal real-time performance...")
    
    resolutions = [
        (320, 240, "QVGA - Ultra Fast"),
        (640, 480, "VGA - Balanced"), 
        (1280, 720, "HD - High Quality"),
    ]
    
    results = []
    
    for width, height, description in resolutions:
        print(f"\nTesting {description} ({width}x{height})...")
        
        # Configure camera
        test_config = picam2.create_preview_configuration(
            main={"format": "RGB888", "size": (width, height)},
            controls={"FrameRate": 120}
        )
        
        picam2.stop()
        picam2.configure(test_config)
        picam2.start()
        time.sleep(0.5)
        
        # Short speed test
        frame_count = 0
        start_time = time.time()
        test_duration = 2  # Short test
        
        try:
            while (time.time() - start_time) < test_duration:
                frame = picam2.capture_array()
                # Simulate basic processing
                frame_mean = np.mean(frame)
                frame_count += 1
        except:
            pass
        
        elapsed = time.time() - start_time
        fps = frame_count / elapsed
        
        results.append((description, width, height, fps))
        print(f"  Result: {fps:.1f} FPS")
    
    print(f"\n=== Benchmark Summary ===")
    for desc, w, h, fps in results:
        print(f"{desc:20} | {w:4}x{h:<4} | {fps:5.1f} FPS")
    
    # Recommendation
    best_balanced = max(results, key=lambda x: x[3] if x[1] <= 640 else x[3] * 0.5)
    print(f"\n💡 Recommended for real-time: {best_balanced[0]} ({best_balanced[3]:.1f} FPS)")

def main():
    """Main function to run all camera tests"""
    print("=== Raspberry Pi 5 Camera Test - Pure picamera2 ===")
    print("Camera Module 3 Wide Angle")
    print("Tests: Image, High-Speed Video, Frame Rate Analysis")
    print()
    
    # Create output folder
    output_folder = create_output_folder()
    
    # Initialize picamera2
    print("Initializing camera...")
    picam2 = Picamera2()
    
    try:
        print("Camera initialized successfully!")
        print()
        
        # Test 1: High-quality image capture
        print("=== TEST 1: Image Capture ===")
        image_file = capture_image(picam2, output_folder)
        time.sleep(1)
        
        # Test 2: High-speed video recording
        print("\n=== TEST 2: High-Speed Video (60 FPS) ===")
        video_file = capture_high_speed_video(picam2, output_folder, duration_seconds=2, target_fps=60)
        time.sleep(1)
        
        # Test 3: Raw frame capture speed test
        print("\n=== TEST 3: Raw Frame Speed Test ===")
        speed_results = speed_test_raw_frames(picam2, test_duration=5)
        
        # Test 4: Resolution benchmark
        print("\n=== TEST 4: Resolution Benchmark ===")
        benchmark_different_resolutions(picam2)
        
        # Summary
        print("\n" + "="*50)
        print("=== TEST SUMMARY ===")
        print(f"Output folder: {output_folder}/")
        print(f"Image file: {os.path.basename(image_file) if image_file else 'Failed'}")
        print(f"Video file: {os.path.basename(video_file) if video_file else 'Failed'}")
        if speed_results:
            print(f"Raw frame rate: {speed_results['fps']:.1f} FPS")
            print(f"Suitable for real-time: {'Yes' if speed_results['fps'] >= 30 else 'Needs optimization'}")
        
        print("\n💡 For real-time applications, use the frame rate from Test 3!")
        print("💡 Consider the resolution benchmark results for optimal performance.")
        
    except Exception as e:
        print(f"Error during testing: {e}")
        
    finally:
        print("\nStopping camera...")
        picam2.stop()
        print("Tests completed!")

if __name__ == "__main__":
    main()