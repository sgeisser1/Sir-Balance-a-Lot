import cv2
import numpy as np
import math
import random
from flask import Flask, render_template_string, request, jsonify, send_file
import os
import uuid
import zipfile
from io import BytesIO
import json

class PendulumSimulator:
    def __init__(self, width=800, height=600):
        self.width = width
        self.height = height
        self.center_x = width // 2
        self.center_y = height // 2
        
        # Pendulum parameters
        self.disk_radius = 150
        self.rod_length = 300
        self.rod_width = 12
        self.connection_offset = 120  # Distance from disk center to rod connection point
        
        # Color markers (circles)
        self.red_marker_radius = 6    # Disk center
        self.green_marker_radius = 6  # Rod connection point
        self.blue_marker_radius = 8   # Rod end
        
        # Motion parameters
        self.disk_angle = 0.0  # Disk rotation angle (alpha)
        self.rod_angle = 0.0   # Absolute rod angle (beta) - not relative to disk!
        self.disk_velocity = 0.0
        self.rod_velocity = 0.0
        
        # Motion constraints
        self.max_disk_speed = 3.0  # degrees per frame
        self.max_rod_speed = 2.5   # degrees per frame
        self.rod_damping = 0.98
        self.disk_damping = 0.99
        
        # Rendering parameters
        self.motion_blur_factor = 0.0
        self.anti_aliasing_samples = 4
        self.lighting_enabled = True
        
        # Background and lighting
        self.background_color = (240, 240, 240)  # Light gray
        self.ambient_light = 0.7
        self.light_direction = np.array([0.3, -0.5, 1.0])  # Light from top-right
        self.light_direction = self.light_direction / np.linalg.norm(self.light_direction)
        
        # Flask app for web interface
        self.app = Flask(__name__)
        self.setup_routes()
        self.generated_frames = {}
        
    def setup_routes(self):
        @self.app.route('/')
        def index():
            return render_template_string(SIMULATOR_TEMPLATE)
        
        @self.app.route('/generate_frames', methods=['POST'])
        def generate_frames():
            params = request.json
            
            num_frames = params.get('num_frames', 50)
            motion_blur = params.get('motion_blur', 0.0)
            motion_speed = params.get('motion_speed', 1.0)
            rod_range = params.get('rod_range', 90.0)
            
            # Generate frame sequence
            frames = self.generate_frame_sequence(
                num_frames=num_frames,
                motion_blur=motion_blur,
                motion_speed=motion_speed,
                rod_range=rod_range
            )
            
            # Store frames with unique ID
            sequence_id = str(uuid.uuid4())
            self.generated_frames[sequence_id] = frames
            
            return jsonify({
                'success': True,
                'sequence_id': sequence_id,
                'num_frames': len(frames),
                'preview_frame': self._encode_frame(frames[0])
            })
        
        @self.app.route('/get_frame/<sequence_id>/<int:frame_index>')
        def get_frame(sequence_id, frame_index):
            if sequence_id not in self.generated_frames:
                return jsonify({'error': 'Sequence not found'})
            
            frames = self.generated_frames[sequence_id]
            if frame_index >= len(frames):
                return jsonify({'error': 'Frame index out of range'})
            
            return jsonify({
                'frame': self._encode_frame(frames[frame_index]),
                'frame_index': frame_index,
                'total_frames': len(frames)
            })
        
        @self.app.route('/save_current_frame/<sequence_id>/<int:frame_index>')
        def save_current_frame(sequence_id, frame_index):
            if sequence_id not in self.generated_frames:
                return jsonify({'error': 'Sequence not found'})
            
            frames = self.generated_frames[sequence_id]
            if frame_index >= len(frames):
                return jsonify({'error': 'Frame index out of range'})
            
            frame = frames[frame_index]
            
            # Encode frame as PNG
            _, buffer = cv2.imencode('.png', frame)
            
            return send_file(
                BytesIO(buffer.tobytes()),
                mimetype='image/png',
                as_attachment=True,
                download_name=f'pendulum_frame_{frame_index:04d}.png'
            )
            if sequence_id not in self.generated_frames:
                return jsonify({'error': 'Sequence not found'})
            
            frames = self.generated_frames[sequence_id]
            
            # Create zip file in memory
            zip_buffer = BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                for i, frame in enumerate(frames):
                    # Encode frame as PNG
                    _, buffer = cv2.imencode('.png', frame)
                    zip_file.writestr(f'frame_{i:04d}.png', buffer.tobytes())
                
                # Add metadata
                metadata = {
                    'num_frames': len(frames),
                    'frame_size': [self.width, self.height],
                    'generated_by': 'PendulumSimulator'
                }
                zip_file.writestr('metadata.json', json.dumps(metadata, indent=2))
            
            zip_buffer.seek(0)
            return send_file(
                BytesIO(zip_buffer.read()),
                mimetype='application/zip',
                as_attachment=True,
                download_name=f'pendulum_frames_{sequence_id[:8]}.zip'
            )
        
        @self.app.route('/create_video/<sequence_id>')
        def create_video(sequence_id):
            if sequence_id not in self.generated_frames:
                return jsonify({'error': 'Sequence not found'})
            
            frames = self.generated_frames[sequence_id]
            video_path = self.create_video_from_frames(frames, sequence_id)
            
            return send_file(
                video_path,
                mimetype='video/mp4',
                as_attachment=True,
                download_name=f'pendulum_simulation_{sequence_id[:8]}.mp4'
            )
    
    def _encode_frame(self, frame):
        """Encode frame as base64 for web display"""
        _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        import base64
        return base64.b64encode(buffer).decode('utf-8')
    
    def generate_frame_sequence(self, num_frames=50, motion_blur=0.0, motion_speed=1.0, rod_range=90.0):
        """Generate a sequence of frames with realistic motion"""
        frames = []
        
        # Reset motion state
        self.disk_angle = random.uniform(0, 360)
        self.rod_angle = random.uniform(-rod_range/2, rod_range/2)
        self.disk_velocity = random.uniform(-self.max_disk_speed, self.max_disk_speed) * motion_speed
        self.rod_velocity = random.uniform(-self.max_rod_speed, self.max_rod_speed) * motion_speed
        
        # Store previous positions for motion blur
        prev_disk_angle = self.disk_angle
        prev_rod_angle = self.rod_angle
        
        for frame_idx in range(num_frames):
            # Update motion with physics-like behavior
            self._update_motion(motion_speed, rod_range)
            
            # Calculate motion blur positions
            if motion_blur > 0 and frame_idx > 0:
                blur_samples = max(3, int(motion_blur * 10))
                frame = self._render_frame_with_motion_blur(
                    prev_disk_angle, prev_rod_angle, 
                    self.disk_angle, self.rod_angle, 
                    blur_samples
                )
            else:
                frame = self._render_frame()
            
            frames.append(frame)
            
            # Store current positions for next frame's motion blur
            prev_disk_angle = self.disk_angle
            prev_rod_angle = self.rod_angle
        
        return frames
    
    def _update_motion(self, motion_speed, rod_range):
        """Update motion with realistic physics-like behavior"""
        # Add some randomness to create natural-looking motion
        disk_acceleration = random.uniform(-0.5, 0.5) * motion_speed
        rod_acceleration = random.uniform(-0.4, 0.4) * motion_speed
        
        # Add restoring force for rod (like gravity effect)
        rod_restoring_force = -0.015 * self.rod_angle * motion_speed
        rod_acceleration += rod_restoring_force
        
        # Disk can have some coupling with rod motion (realistic interaction)
        coupling_force = 0.002 * self.rod_velocity * motion_speed
        disk_acceleration += coupling_force
        
        # Update velocities
        self.disk_velocity += disk_acceleration
        self.rod_velocity += rod_acceleration
        
        # Apply damping
        self.disk_velocity *= self.disk_damping
        self.rod_velocity *= self.rod_damping
        
        # Limit velocities
        self.disk_velocity = np.clip(self.disk_velocity, 
                                   -self.max_disk_speed * motion_speed, 
                                   self.max_disk_speed * motion_speed)
        self.rod_velocity = np.clip(self.rod_velocity, 
                                   -self.max_rod_speed * motion_speed, 
                                   self.max_rod_speed * motion_speed)
        
        # Update positions
        self.disk_angle += self.disk_velocity
        self.rod_angle += self.rod_velocity
        
        # Keep angles in bounds
        self.disk_angle = self.disk_angle % 360
        self.rod_angle = np.clip(self.rod_angle, -rod_range, rod_range)
        
        # Bounce rod at limits
        if abs(self.rod_angle) >= rod_range * 0.95:
            self.rod_velocity *= -0.8
    
    def _render_frame_with_motion_blur(self, prev_disk_angle, prev_rod_angle, 
                                     curr_disk_angle, curr_rod_angle, blur_samples):
        """Render frame with motion blur effect"""
        # Create multiple sub-frames and blend them
        blurred_frame = np.zeros((self.height, self.width, 3), dtype=np.float32)
        
        for i in range(blur_samples):
            t = i / (blur_samples - 1) if blur_samples > 1 else 0
            
            # Interpolate between previous and current positions
            interp_disk_angle = prev_disk_angle + t * (curr_disk_angle - prev_disk_angle)
            interp_rod_angle = prev_rod_angle + t * (curr_rod_angle - prev_rod_angle)
            
            # Temporarily set interpolated positions
            old_disk_angle = self.disk_angle
            old_rod_angle = self.rod_angle
            self.disk_angle = interp_disk_angle
            self.rod_angle = interp_rod_angle
            
            # Render sub-frame WITHOUT angle display (to avoid blur on text)
            sub_frame = self._render_frame_without_angles()
            blurred_frame += sub_frame.astype(np.float32) / blur_samples
            
            # Restore current positions
            self.disk_angle = old_disk_angle
            self.rod_angle = old_rod_angle
        
        # Convert to uint8 and add crisp angle display
        final_frame = np.clip(blurred_frame, 0, 255).astype(np.uint8)
        self._draw_angle_display(final_frame)
        
        return final_frame
    
    def _render_frame(self):
        """Render a single frame"""
        frame = self._render_frame_without_angles()
        self._draw_angle_display(frame)
        return frame
    
    def _render_frame_without_angles(self):
        """Render a single frame without angle display (for motion blur)"""
        # Create high-resolution frame for anti-aliasing
        scale = self.anti_aliasing_samples
        hr_width = self.width * scale
        hr_height = self.height * scale
        hr_frame = np.full((hr_height, hr_width, 3), self.background_color, dtype=np.uint8)
        
        # Scale parameters for high-res rendering
        hr_center_x = self.center_x * scale
        hr_center_y = self.center_y * scale
        hr_disk_radius = self.disk_radius * scale
        hr_rod_length = self.rod_length * scale
        hr_rod_width = self.rod_width * scale
        hr_connection_offset = self.connection_offset * scale
        
        # Calculate rod connection point (green dot) position on the disk
        disk_rad = math.radians(self.disk_angle)
        connection_x = hr_center_x + hr_connection_offset * math.cos(disk_rad)
        connection_y = hr_center_y + hr_connection_offset * math.sin(disk_rad)
        
        # Calculate rod end position (blue dot) - absolute angle from connection point
        rod_rad = math.radians(self.rod_angle)
        rod_end_x = connection_x + hr_rod_length * math.cos(rod_rad)
        rod_end_y = connection_y + hr_rod_length * math.sin(rod_rad)
        
        # Draw disk with realistic shading and rotation indicator
        self._draw_realistic_disk(hr_frame, hr_center_x, hr_center_y, hr_disk_radius, scale)
        
        # Draw pendulum rod from connection point to end
        self._draw_realistic_rod(hr_frame, connection_x, connection_y, rod_end_x, rod_end_y, hr_rod_width, scale)
        
        # Draw color markers (circles)
        self._draw_color_markers(hr_frame, hr_center_x, hr_center_y, connection_x, connection_y, rod_end_x, rod_end_y, scale)
        
        # Downsample for anti-aliasing
        frame = cv2.resize(hr_frame, (self.width, self.height), interpolation=cv2.INTER_AREA)
        
        return frame
    
    def _draw_realistic_disk(self, frame, center_x, center_y, radius, scale):
        """Draw disk with realistic lighting, shading, and rotation indicators"""
        # Create disk mask
        y, x = np.ogrid[:frame.shape[0], :frame.shape[1]]
        mask = (x - center_x)**2 + (y - center_y)**2 <= radius**2
        
        # Base disk color (white/light gray)
        disk_color = np.array([250, 250, 250])
        
        if self.lighting_enabled:
            # Calculate lighting for each pixel in the disk
            for dy in range(-int(radius), int(radius) + 1):
                for dx in range(-int(radius), int(radius) + 1):
                    if dx*dx + dy*dy <= radius*radius:
                        px_x = int(center_x + dx)
                        px_y = int(center_y + dy)
                        
                        if 0 <= px_x < frame.shape[1] and 0 <= px_y < frame.shape[0]:
                            # Calculate surface normal (assuming sphere)
                            norm_x = dx / radius
                            norm_y = dy / radius
                            norm_z = math.sqrt(max(0, 1 - norm_x*norm_x - norm_y*norm_y))
                            normal = np.array([norm_x, norm_y, norm_z])
                            
                            # Calculate lighting
                            light_intensity = max(0, np.dot(normal, self.light_direction))
                            total_light = self.ambient_light + (1 - self.ambient_light) * light_intensity
                            
                            # Apply lighting to color
                            lit_color = disk_color * total_light
                            frame[px_y, px_x] = np.clip(lit_color, 0, 255)
        else:
            frame[mask] = disk_color
        
        # Draw disk border
        cv2.circle(frame, (int(center_x), int(center_y)), int(radius), (0, 0, 0), max(2, scale))
        
        # Add rotation indicators on the disk
        self._draw_disk_rotation_indicators(frame, center_x, center_y, radius, scale)
    
    def _draw_disk_rotation_indicators(self, frame, center_x, center_y, radius, scale):
        """Draw visual indicators on the disk to show rotation"""
        # Draw radial lines from center at specific angles to show rotation
        line_color = (120, 120, 120)  # Gray color for visibility
        line_thickness = max(1, scale)
        
        # Draw 4 radial lines spaced 90 degrees apart
        for i in range(4):
            angle = math.radians(self.disk_angle + i * 90)
            line_length = radius * 0.7  # Don't go all the way to edge
            
            end_x = center_x + line_length * math.cos(angle)
            end_y = center_y + line_length * math.sin(angle)
            
            cv2.line(frame, (int(center_x), int(center_y)), 
                    (int(end_x), int(end_y)), line_color, line_thickness)
        
        # Draw a small arc/mark at the edge to show rotation direction
        arc_radius = int(radius * 0.85)
        arc_start_angle = int(self.disk_angle - 15)
        arc_end_angle = int(self.disk_angle + 15)
        arc_color = (80, 80, 80)  # Darker gray
        arc_thickness = max(2, scale * 2)
        
        cv2.ellipse(frame, (int(center_x), int(center_y)), 
                   (arc_radius, arc_radius), 0, arc_start_angle, arc_end_angle, 
                   arc_color, arc_thickness)
    
    def _draw_realistic_rod(self, frame, start_x, start_y, end_x, end_y, width, scale):
        """Draw rod with realistic appearance"""
        # Rod color (metallic gray)
        rod_color = (180, 180, 180)
        border_color = (0, 0, 0)
        
        # Draw rod body
        cv2.line(frame, (int(start_x), int(start_y)), (int(end_x), int(end_y)), 
                rod_color, int(width))
        
        # Draw rod border
        cv2.line(frame, (int(start_x), int(start_y)), (int(end_x), int(end_y)), 
                border_color, max(2, int(width * 0.15)))
        
        # Add some highlight for 3D effect
        if self.lighting_enabled:
            # Calculate perpendicular offset for highlight
            rod_angle = math.atan2(end_y - start_y, end_x - start_x)
            highlight_offset_x = int(width * 0.25 * math.cos(rod_angle + math.pi/2))
            highlight_offset_y = int(width * 0.25 * math.sin(rod_angle + math.pi/2))
            
            highlight_color = (220, 220, 220)
            cv2.line(frame, 
                    (int(start_x + highlight_offset_x), int(start_y + highlight_offset_y)), 
                    (int(end_x + highlight_offset_x), int(end_y + highlight_offset_y)), 
                    highlight_color, max(2, int(width * 0.4)))
    
    def _draw_color_markers(self, frame, center_x, center_y, connection_x, connection_y, rod_end_x, rod_end_y, scale):
        """Draw colored circular markers with realistic appearance"""
        
        # Red marker (disk center) - solid circle
        red_radius = int(self.red_marker_radius * scale)
        cv2.circle(frame, (int(center_x), int(center_y)), red_radius, (0, 0, 200), -1)  # Dark red fill
        cv2.circle(frame, (int(center_x), int(center_y)), red_radius, (0, 0, 0), max(1, scale))  # Black border
        
        # Green marker (connection point) - solid circle
        green_radius = int(self.green_marker_radius * scale)
        cv2.circle(frame, (int(connection_x), int(connection_y)), green_radius, (0, 180, 0), -1)  # Dark green fill
        cv2.circle(frame, (int(connection_x), int(connection_y)), green_radius, (0, 0, 0), max(1, scale))  # Black border
        
        # Blue marker (rod end) - solid circle
        blue_radius = int(self.blue_marker_radius * scale)
        cv2.circle(frame, (int(rod_end_x), int(rod_end_y)), blue_radius, (200, 0, 0), -1)  # Dark blue fill
        cv2.circle(frame, (int(rod_end_x), int(rod_end_y)), blue_radius, (0, 0, 0), max(1, scale))  # Black border
    
    def _draw_angle_display(self, frame):
        """Draw angle values in upper right corner"""
        # Normalize angles for display
        alpha = self.disk_angle % 360
        beta = self.rod_angle % 360
        
        # Text properties
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.6
        thickness = 2
        text_color = (50, 50, 50)  # Dark gray
        bg_color = (255, 255, 255)  # White background
        
        # Format angle text
        alpha_text = f"α = {alpha:.1f}°"
        beta_text = f"β = {beta:.1f}°"
        
        # Calculate text sizes
        (alpha_w, alpha_h), _ = cv2.getTextSize(alpha_text, font, font_scale, thickness)
        (beta_w, beta_h), _ = cv2.getTextSize(beta_text, font, font_scale, thickness)
        
        # Position in upper right corner
        margin = 10
        box_width = max(alpha_w, beta_w) + 20
        box_height = alpha_h + beta_h + 30
        
        box_x = self.width - box_width - margin
        box_y = margin
        
        # Draw background rectangle
        cv2.rectangle(frame, (box_x, box_y), (box_x + box_width, box_y + box_height), bg_color, -1)
        cv2.rectangle(frame, (box_x, box_y), (box_x + box_width, box_y + box_height), (0, 0, 0), 1)
        
        # Draw text
        alpha_text_x = box_x + 10
        alpha_text_y = box_y + alpha_h + 10
        beta_text_x = box_x + 10
        beta_text_y = alpha_text_y + beta_h + 10
        
        cv2.putText(frame, alpha_text, (alpha_text_x, alpha_text_y), font, font_scale, text_color, thickness)
        cv2.putText(frame, beta_text, (beta_text_x, beta_text_y), font, font_scale, text_color, thickness)
    
    def create_video_from_frames(self, frames, sequence_id):
        """Create MP4 video from frame sequence"""
        video_path = f'pendulum_video_{sequence_id[:8]}.mp4'
        
        # Create video writer
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(video_path, fourcc, 30.0, (self.width, self.height))
        
        for frame in frames:
            out.write(frame)
        
        out.release()
        return video_path
    
    def run_web_interface(self, host='0.0.0.0', port=5001, debug=False):
        """Start the web interface"""
        self.app.run(host=host, port=port, debug=debug)

# HTML Template for the simulator interface
SIMULATOR_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Eccentric Pendulum Motion Simulator</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        h1 { color: #333; text-align: center; }
        
        .description { background: #e8f4fd; padding: 15px; border-radius: 8px; margin: 20px 0; }
        .description h3 { margin-top: 0; color: #2c3e50; }
        .description ul { margin: 10px 0; }
        .description li { margin: 5px 0; }
        
        .controls-section { background: #f8f9fa; padding: 20px; border-radius: 8px; margin: 20px 0; }
        .controls-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; }
        .control-group { background: white; padding: 15px; border-radius: 5px; border: 1px solid #ddd; }
        .control-group h4 { margin: 0 0 10px 0; color: #2c3e50; }
        
        .slider-group { margin: 10px 0; }
        .slider-group label { display: block; margin-bottom: 5px; font-weight: bold; }
        .slider-group input { width: 100%; }
        .value-display { color: #666; font-size: 0.9em; }
        
        .preview-section { margin: 30px 0; text-align: center; }
        .preview-frame { max-width: 100%; max-height: 400px; border: 2px solid #ddd; border-radius: 8px; }
        
        .frame-navigation { margin: 20px 0; text-align: center; }
        .frame-controls { display: inline-flex; gap: 10px; align-items: center; }
        
        .results-section { background: #e8f4fd; padding: 20px; border-radius: 8px; margin: 20px 0; }
        
        .btn { padding: 12px 24px; margin: 5px; border: none; border-radius: 5px; cursor: pointer; font-size: 14px; transition: all 0.3s; }
        .btn-primary { background: #007bff; color: white; }
        .btn-primary:hover { background: #0056b3; }
        .btn-success { background: #28a745; color: white; }
        .btn-success:hover { background: #1e7e34; }
        .btn-warning { background: #ffc107; color: black; }
        .btn-warning:hover { background: #e0a800; }
        .btn:disabled { opacity: 0.5; cursor: not-allowed; }
        
        .loading { display: none; text-align: center; color: #666; }
        .progress-bar { width: 100%; height: 20px; background: #e9ecef; border-radius: 10px; overflow: hidden; margin: 10px 0; }
        .progress-fill { height: 100%; background: #007bff; transition: width 0.3s; }
        
        .status { text-align: center; margin: 20px 0; padding: 10px; border-radius: 5px; }
        .status.success { background: #d4edda; border: 1px solid #c3e6cb; color: #155724; }
        .status.error { background: #f8d7da; border: 1px solid #f5c6cb; color: #721c24; }
        
        .color-legend { display: flex; justify-content: center; gap: 20px; margin: 15px 0; }
        .color-item { display: flex; align-items: center; gap: 5px; }
        .color-dot { width: 12px; height: 12px; border-radius: 50%; border: 1px solid #000; }
        .red-dot { background: #c80000; }
        .green-dot { background: #00b400; }
        .blue-dot { background: #c80000; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🎬 Eccentric Pendulum Motion Simulator</h1>
        <p style="text-align: center; color: #666;">Generate realistic eccentric pendulum motion frames for vision algorithm testing</p>
        
        <div class="description">
            <h3>📐 System Description</h3>
            <p><strong>Eccentric Pendulum Setup:</strong></p>
            <ul>
                <li><strong>Disk:</strong> Rotates around its center (red dot), with angle <strong>α</strong></li>
                <li><strong>Rod Connection:</strong> Green dot is offset from disk center, rotates with the disk</li>
                <li><strong>Rod:</strong> Connected to green dot, can rotate freely with absolute angle <strong>β</strong></li>
                <li><strong>Rod End:</strong> Blue dot marks the end of the rod</li>
            </ul>
            <div class="color-legend">
                <div class="color-item">
                    <div class="color-dot red-dot"></div>
                    <span>Red: Disk center (rotation axis)</span>
                </div>
                <div class="color-item">
                    <div class="color-dot green-dot"></div>
                    <span>Green: Rod connection point</span>
                </div>
                <div class="color-item">
                    <div class="color-dot blue-dot"></div>
                    <span>Blue: Rod end point</span>
                </div>
            </div>
        </div>
        
        <div class="controls-section">
            <h3>📐 Simulation Parameters</h3>
            <div class="controls-grid">
                <div class="control-group">
                    <h4>🎞️ Animation Settings</h4>
                    <div class="slider-group">
                        <label>Number of Frames: <span class="value-display" id="numFramesVal">50</span></label>
                        <input type="range" id="numFrames" min="10" max="200" value="50">
                    </div>
                    <div class="slider-group">
                        <label>Motion Speed: <span class="value-display" id="motionSpeedVal">1.0x</span></label>
                        <input type="range" id="motionSpeed" min="0.1" max="3.0" step="0.1" value="1.0">
                    </div>
                </div>
                
                <div class="control-group">
                    <h4>🌀 Motion Blur</h4>
                    <div class="slider-group">
                        <label>Blur Intensity: <span class="value-display" id="motionBlurVal">0.0</span></label>
                        <input type="range" id="motionBlur" min="0" max="1" step="0.1" value="0">
                    </div>
                    <p style="font-size: 0.8em; color: #666;">0 = Sharp, 1 = Maximum blur</p>
                </div>
                
                <div class="control-group">
                    <h4>📐 Rod Range</h4>
                    <div class="slider-group">
                        <label>Rod Angle Range: <span class="value-display" id="rodRangeVal">90°</span></label>
                        <input type="range" id="rodRange" min="30" max="180" value="90">
                    </div>
                    <p style="font-size: 0.8em; color: #666;">Maximum absolute rod angle β</p>
                </div>
            </div>
            
            <div style="text-align: center; margin-top: 20px;">
                <button class="btn btn-primary" onclick="generateFrames()">🎬 Generate Frames</button>
            </div>
        </div>
        
        <div class="loading" id="loadingSection">
            <h3>⏳ Generating Frames...</h3>
            <div class="progress-bar">
                <div class="progress-fill" id="progressFill" style="width: 0%"></div>
            </div>
            <p>Please wait while the simulation renders...</p>
        </div>
        
        <div id="statusMessage" class="status" style="display: none;"></div>
        
        <div class="preview-section" id="previewSection" style="display: none;">
            <h3>🖼️ Frame Preview</h3>
            <p style="color: #666;">Angles α (disk) and β (rod) are displayed in the upper right corner of each frame</p>
            <img id="previewFrame" class="preview-frame" src="" alt="Generated frame">
            
            <div class="frame-navigation">
                <div class="frame-controls">
                    <button class="btn btn-warning" onclick="previousFrame()">⏮️ Previous</button>
                    <span>Frame <span id="currentFrameIndex">1</span> of <span id="totalFrames">1</span></span>
                    <button class="btn btn-warning" onclick="nextFrame()">Next ⏭️</button>
                </div>
                <div style="margin-top: 15px;">
                    <button class="btn btn-success" onclick="saveCurrentFrame()">💾 Save This Frame</button>
                </div>
                <p style="color: #666; font-size: 0.9em; margin-top: 10px;">Use arrow keys to navigate frames</p>
            </div>
        </div>
        
        <div class="results-section" id="resultsSection" style="display: none;">
            <h3>💾 Save & Export Options</h3>
            <div style="text-align: center;">
                <div style="margin-bottom: 15px;">
                    <button class="btn btn-success" onclick="saveCurrentFrame()" style="font-size: 16px; padding: 15px 30px;">
                        💾 Save Current Frame (PNG)
                    </button>
                </div>
                <div>
                    <button class="btn btn-success" onclick="downloadFrames()">📁 Download All Frames (ZIP)</button>
                    <button class="btn btn-success" onclick="createVideo()">🎥 Create Video (MP4)</button>
                </div>
            </div>
            <p style="text-align: center; margin-top: 15px; color: #666;">
                Individual frames saved as PNG with crisp angle displays. All frames include α (disk angle) and β (rod angle) in the corner.
            </p>
        </div>
    </div>

    <script>
        let currentSequenceId = null;
        let currentFrameIndex = 0;
        let totalFramesCount = 0;
        
        // Update slider value displays
        document.querySelectorAll('input[type="range"]').forEach(slider => {
            slider.addEventListener('input', function() {
                const valueSpan = document.getElementById(this.id + 'Val');
                let value = this.value;
                
                if (this.id === 'motionSpeed') {
                    value += 'x';
                } else if (this.id === 'rodRange') {
                    value += '°';
                }
                
                valueSpan.textContent = value;
            });
        });
        
        function generateFrames() {
            const params = {
                num_frames: parseInt(document.getElementById('numFrames').value),
                motion_blur: parseFloat(document.getElementById('motionBlur').value),
                motion_speed: parseFloat(document.getElementById('motionSpeed').value),
                rod_range: parseFloat(document.getElementById('rodRange').value)
            };
            
            // Show loading
            document.getElementById('loadingSection').style.display = 'block';
            document.getElementById('previewSection').style.display = 'none';
            document.getElementById('resultsSection').style.display = 'none';
            document.getElementById('statusMessage').style.display = 'none';
            
            // Simulate progress
            let progress = 0;
            const progressInterval = setInterval(() => {
                progress += Math.random() * 10;
                if (progress >= 95) {
                    clearInterval(progressInterval);
                    progress = 95;
                }
                document.getElementById('progressFill').style.width = progress + '%';
            }, 200);
            
            fetch('/generate_frames', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(params)
            })
            .then(response => response.json())
            .then(data => {
                clearInterval(progressInterval);
                document.getElementById('progressFill').style.width = '100%';
                
                if (data.success) {
                    currentSequenceId = data.sequence_id;
                    totalFramesCount = data.num_frames;
                    currentFrameIndex = 0;
                    
                    // Show preview
                    document.getElementById('previewFrame').src = 'data:image/jpeg;base64,' + data.preview_frame;
                    document.getElementById('totalFrames').textContent = totalFramesCount;
                    document.getElementById('currentFrameIndex').textContent = '1';
                    
                    // Hide loading, show results
                    setTimeout(() => {
                        document.getElementById('loadingSection').style.display = 'none';
                        document.getElementById('previewSection').style.display = 'block';
                        document.getElementById('resultsSection').style.display = 'block';
                        
                        showStatus('✅ Frames generated successfully! Angles α and β are shown in each frame.', 'success');
                    }, 500);
                } else {
                    document.getElementById('loadingSection').style.display = 'none';
                    showStatus('❌ Error generating frames: ' + (data.error || 'Unknown error'), 'error');
                }
            })
            .catch(error => {
                clearInterval(progressInterval);
                document.getElementById('loadingSection').style.display = 'none';
                showStatus('❌ Network error: ' + error.message, 'error');
            });
        }
        
        function showStatus(message, type) {
            const statusDiv = document.getElementById('statusMessage');
            statusDiv.textContent = message;
            statusDiv.className = 'status ' + type;
            statusDiv.style.display = 'block';
            
            if (type === 'success') {
                setTimeout(() => {
                    statusDiv.style.display = 'none';
                }, 4000);
            }
        }
        
        function loadFrame(frameIndex) {
            if (!currentSequenceId) return;
            
            fetch(`/get_frame/${currentSequenceId}/${frameIndex}`)
                .then(response => response.json())
                .then(data => {
                    if (data.frame) {
                        document.getElementById('previewFrame').src = 'data:image/jpeg;base64,' + data.frame;
                        document.getElementById('currentFrameIndex').textContent = frameIndex + 1;
                        currentFrameIndex = frameIndex;
                    }
                })
                .catch(error => console.error('Error loading frame:', error));
        }
        
        function previousFrame() {
            if (currentFrameIndex > 0) {
                loadFrame(currentFrameIndex - 1);
            }
        }
        
        function nextFrame() {
            if (currentFrameIndex < totalFramesCount - 1) {
                loadFrame(currentFrameIndex + 1);
            }
        }
        
        function saveCurrentFrame() {
            if (!currentSequenceId) return;
            
            showStatus('💾 Saving current frame...', 'success');
            window.location.href = `/save_current_frame/${currentSequenceId}/${currentFrameIndex}`;
        }
        
        function downloadFrames() {
            if (!currentSequenceId) return;
            
            showStatus('📦 Preparing download of all frames...', 'success');
            window.location.href = `/download_frames/${currentSequenceId}`;
        }
        
        function createVideo() {
            if (!currentSequenceId) return;
            
            showStatus('🎥 Creating video...', 'success');
            window.location.href = `/create_video/${currentSequenceId}`;
        }
        
        // Keyboard navigation
        document.addEventListener('keydown', function(event) {
            if (currentSequenceId) {
                if (event.key === 'ArrowLeft') {
                    previousFrame();
                } else if (event.key === 'ArrowRight') {
                    nextFrame();
                }
            }
        });
    </script>
</body>
</html>
'''

# Example usage
if __name__ == "__main__":
    simulator = PendulumSimulator(width=800, height=600)
    
    print("Starting Eccentric Pendulum Motion Simulator...")
    print("Access the web interface at: http://localhost:5001")
    print("Generate realistic eccentric pendulum motion frames with:")
    print("- Independent disk (α) and rod (β) rotation angles")
    print("- Circular color markers as specified")
    print("- Angle displays in upper right corner")
    print("Press Ctrl+C to stop")
    
    try:
        simulator.run_web_interface(host='0.0.0.0', port=5001, debug=False)
    except KeyboardInterrupt:
        print("\nShutting down simulator...")