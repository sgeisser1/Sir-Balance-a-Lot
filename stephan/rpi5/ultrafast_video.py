#!/usr/bin/env python3
"""
Ultra-minimal, maximum speed frame capture
For when you need the absolute fastest frame rate possible
"""

import cv2
import numpy as np
import time
from picamera2 import Picamera2

def ultra_fast_capture():
    """Absolute fastest frame capture method"""
    
    # Initialize camera with minimal configuration
    picam2 = Picamera2()
    
    # Use smallest resolution for maximum speed
    config = picam2.create_preview_configuration(
        main={"format": "RGB888", "size": (320, 240)},  # Very small for speed
        controls={"FrameRate": 120}  # Try for high framerate
    )
    picam2.configure(config)
    
    # Start camera
    picam2.start()
    time.sleep(1)
    
    print("Ultra-fast capture started. Press Ctrl+C to stop.")
    print("This will show FPS and do basic color detection.")
    
    # FPS tracking
    fps_counter = 0
    start_time = time.time()
    
    try:
        while True:
            # Capture frame (fastest method)
            frame = picam2.capture_array()  # Direct numpy array
            
            # YOUR PROCESSING HERE - keep it minimal for speed!
            # Example: Simple color detection
            
            # Quick red detection (example)
            red_pixels = np.sum((frame[:,:,0] > 150) & 
                               (frame[:,:,1] < 100) & 
                               (frame[:,:,2] < 100))
            
            # Count frames
            fps_counter += 1
            
            # Print FPS every second
            if fps_counter % 60 == 0:
                elapsed = time.time() - start_time
                current_fps = fps_counter / elapsed
                print(f"FPS: {current_fps:.1f} | Red pixels: {red_pixels}")
    
    except KeyboardInterrupt:
        pass
    
    finally:
        elapsed = time.time() - start_time
        avg_fps = fps_counter / elapsed
        print(f"\nFinal average FPS: {avg_fps:.1f}")
        picam2.stop()

def fast_color_detection():
    """Optimized for color detection specifically"""
    
    picam2 = Picamera2()
    
    # Medium resolution - balance between speed and accuracy
    config = picam2.create_preview_configuration(
        main={"format": "RGB888", "size": (640, 480)},
        controls={"FrameRate": 60}
    )
    picam2.configure(config)
    picam2.start()
    time.sleep(1)
    
    print("Fast color detection started...")
    
    # Pre-allocate arrays for speed
    h, w = 480, 640
    
    fps_counter = 0
    start_time = time.time()
    
    try:
        while True:
            # Capture
            frame = picam2.capture_array()
            
            # Fast color detection using numpy vectorization
            # Red detection example
            red_mask = (frame[:,:,0] > 120) & (frame[:,:,1] < 80) & (frame[:,:,2] < 80)
            
            # Green detection
            green_mask = (frame[:,:,1] > 120) & (frame[:,:,0] < 80) & (frame[:,:,2] < 80)
            
            # Blue detection  
            blue_mask = (frame[:,:,2] > 120) & (frame[:,:,0] < 80) & (frame[:,:,1] < 80)
            
            # Count pixels of each color
            red_count = np.sum(red_mask)
            green_count = np.sum(green_mask)
            blue_count = np.sum(blue_mask)
            
            # Find center of mass for largest color
            max_color = max(red_count, green_count, blue_count)
            if max_color > 100:  # Threshold
                if max_color == red_count:
                    color_name = "RED"
                    mask = red_mask
                elif max_color == green_count:
                    color_name = "GREEN"
                    mask = green_mask
                else:
                    color_name = "BLUE"
                    mask = blue_mask
                
                # Fast center of mass calculation
                y_coords, x_coords = np.where(mask)
                if len(x_coords) > 0:
                    center_x = int(np.mean(x_coords))
                    center_y = int(np.mean(y_coords))
                    
                    if fps_counter % 30 == 0:  # Print every 30 frames
                        print(f"{color_name} detected at ({center_x}, {center_y}) - {max_color} pixels")
            
            fps_counter += 1
            
            # FPS display
            if fps_counter % 60 == 0:
                elapsed = time.time() - start_time
                print(f"FPS: {fps_counter/elapsed:.1f}")
    
    except KeyboardInterrupt:
        pass
    
    finally:
        elapsed = time.time() - start_time
        print(f"Average FPS: {fps_counter/elapsed:.1f}")
        picam2.stop()

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "color":
        fast_color_detection()
    else:
        ultra_fast_capture()