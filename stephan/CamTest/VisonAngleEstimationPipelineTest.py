import cv2
import numpy as np
import json
import base64
from flask import Flask, render_template_string, request, jsonify
import os
from werkzeug.utils import secure_filename
import uuid

class PendulumVisionSystem:
    def __init__(self):
        self.uploaded_frames = {}  # Dictionary to store uploaded frames
        self.current_frame_id = None
        self.current_frame = None
        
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
        
        # Edge detection parameters
        self.edge_params = {
            'canny_low': 50,
            'canny_high': 150,
            'hough_threshold': 80,
            'min_line_length': 50,
            'max_line_gap': 10
        }
        
        # Results storage
        self.results = {
            'color_detection': {
                'disk_angle': 0,
                'pendulum_angle': 0,
                'red_center': None,
                'green_center': None,
                'blue_center': None
            },
            'edge_detection': {
                'disk_angle': 0,
                'pendulum_angle': 0,
                'disk_rod_line': None,
                'pendulum_rod_line': None
            }
        }
        
        # Setup Flask app
        self.app = Flask(__name__)
        self.app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
        self.setup_routes()
        
        # Create upload directory
        self.upload_dir = 'uploaded_frames'
        if not os.path.exists(self.upload_dir):
            os.makedirs(self.upload_dir)
        
    def setup_routes(self):
        @self.app.route('/')
        def index():
            frame_list = [{'id': fid, 'name': finfo['name']} 
                         for fid, finfo in self.uploaded_frames.items()]
            return render_template_string(INDEX_TEMPLATE, frames=frame_list)
        
        @self.app.route('/upload_frame', methods=['POST'])
        def upload_frame():
            if 'file' not in request.files:
                return jsonify({'error': 'No file uploaded'})
            
            file = request.files['file']
            if file.filename == '':
                return jsonify({'error': 'No file selected'})
            
            if file and self._allowed_file(file.filename):
                # Generate unique ID for the frame
                frame_id = str(uuid.uuid4())
                filename = secure_filename(file.filename)
                
                # Read the image directly from memory
                file_bytes = np.frombuffer(file.read(), np.uint8)
                frame = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
                
                if frame is not None:
                    # Store frame info
                    self.uploaded_frames[frame_id] = {
                        'name': filename,
                        'frame': frame,
                        'upload_time': None
                    }
                    
                    return jsonify({
                        'success': True, 
                        'frame_id': frame_id,
                        'filename': filename
                    })
                else:
                    return jsonify({'error': 'Invalid image file'})
            
            return jsonify({'error': 'File type not allowed'})
        
        @self.app.route('/select_frame/<frame_id>')
        def select_frame(frame_id):
            if frame_id in self.uploaded_frames:
                self.current_frame_id = frame_id
                self.current_frame = self.uploaded_frames[frame_id]['frame']
                return jsonify({'success': True, 'selected_frame': frame_id})
            return jsonify({'error': 'Frame not found'})
        
        @self.app.route('/delete_frame/<frame_id>')
        def delete_frame(frame_id):
            if frame_id in self.uploaded_frames:
                del self.uploaded_frames[frame_id]
                if self.current_frame_id == frame_id:
                    self.current_frame_id = None
                    self.current_frame = None
                return jsonify({'success': True})
            return jsonify({'error': 'Frame not found'})
        
        @self.app.route('/color_detection')
        def color_detection_page():
            return render_template_string(COLOR_DETECTION_TEMPLATE)
        
        @self.app.route('/edge_detection')
        def edge_detection_page():
            return render_template_string(EDGE_DETECTION_TEMPLATE)
        
        @self.app.route('/get_frame/<method>')
        def get_frame(method):
            if self.current_frame is None:
                return jsonify({'error': 'No frame selected'})
            
            if method == 'color':
                processed = self.process_color_detection(self.current_frame.copy())
            elif method == 'edge':
                processed = self.process_edge_detection(self.current_frame.copy())
            elif method == 'original':
                processed = self.current_frame.copy()
            else:
                processed = self.current_frame
            
            # Encode frame as base64
            _, buffer = cv2.imencode('.jpg', processed)
            frame_base64 = base64.b64encode(buffer).decode('utf-8')
            
            return jsonify({
                'frame': frame_base64,
                'results': self.results[f'{method}_detection'] if method in ['color', 'edge'] else {},
                'frame_info': {
                    'id': self.current_frame_id,
                    'name': self.uploaded_frames[self.current_frame_id]['name'] if self.current_frame_id else None
                }
            })
        
        @self.app.route('/update_params', methods=['POST'])
        def update_params():
            data = request.json
            param_type = data.get('type')
            
            if param_type == 'color':
                # Update color ranges
                for color in ['red', 'green', 'blue']:
                    if color in data:
                        self.color_ranges[color].update(data[color])
            elif param_type == 'edge':
                # Update edge detection parameters
                self.edge_params.update(data.get('params', {}))
            
            return jsonify({'status': 'success'})
    
    def _allowed_file(self, filename):
        """Check if file extension is allowed"""
        ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'tiff'}
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS
    
    def process_color_detection(self, frame):
        """Process frame using color detection approach"""
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        height, width = frame.shape[:2]
        
        # Find color blobs
        red_center = self._find_color_blob(hsv, 'red')
        green_center = self._find_color_blob(hsv, 'green')
        blue_center = self._find_color_blob(hsv, 'blue')
        
        # Draw detected blobs
        if red_center:
            cv2.circle(frame, red_center, 10, (0, 0, 255), -1)
            cv2.putText(frame, 'RED', (red_center[0]-20, red_center[1]-20), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        
        if green_center:
            cv2.circle(frame, green_center, 10, (0, 255, 0), -1)
            cv2.putText(frame, 'GREEN', (green_center[0]-20, green_center[1]-20), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        
        if blue_center:
            cv2.circle(frame, blue_center, 10, (255, 0, 0), -1)
            cv2.putText(frame, 'BLUE', (blue_center[0]-20, blue_center[1]-20), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)
        
        # Calculate angles if all colors are detected
        disk_angle = 0
        pendulum_angle = 0
        
        if red_center and green_center and blue_center:
            # Disk angle: from red center to green center
            disk_angle = self._calculate_angle(red_center, green_center)
            
            # Pendulum angle: from green center to blue center
            pendulum_angle = self._calculate_angle(green_center, blue_center)
            
            # Draw lines
            cv2.line(frame, red_center, green_center, (255, 255, 0), 3)
            cv2.line(frame, green_center, blue_center, (255, 0, 255), 3)
            
            # Draw angle text
            cv2.putText(frame, f'Disk: {disk_angle:.1f}°', (10, 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            cv2.putText(frame, f'Pendulum: {pendulum_angle:.1f}°', (10, 60), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        
        # Update results
        self.results['color_detection'] = {
            'disk_angle': disk_angle,
            'pendulum_angle': pendulum_angle,
            'red_center': red_center,
            'green_center': green_center,
            'blue_center': blue_center
        }
        
        return frame
    
    def process_edge_detection(self, frame):
        """Process frame using edge detection approach"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Apply Gaussian blur
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Edge detection
        edges = cv2.Canny(blurred, self.edge_params['canny_low'], 
                         self.edge_params['canny_high'])
        
        # Find lines using Hough transform
        lines = cv2.HoughLinesP(edges, 1, np.pi/180, 
                               threshold=self.edge_params['hough_threshold'],
                               minLineLength=self.edge_params['min_line_length'],
                               maxLineGap=self.edge_params['max_line_gap'])
        
        disk_rod_line = None
        pendulum_rod_line = None
        all_lines = []
        
        if lines is not None:
            # Process and filter lines
            rod_lines = self._filter_rod_lines(lines, frame.shape)
            all_lines = rod_lines
            
            # Identify disk rod and pendulum rod
            if len(rod_lines) >= 2:
                # Sort by some criteria (e.g., length, position)
                rod_lines.sort(key=lambda line: self._line_length(line), reverse=True)
                disk_rod_line = rod_lines[0]
                pendulum_rod_line = rod_lines[1]
            elif len(rod_lines) == 1:
                disk_rod_line = rod_lines[0]
            
            # Draw all detected lines
            for i, line in enumerate(rod_lines):
                x1, y1, x2, y2 = line
                color = (0, 255, 0) if i < 2 else (0, 255, 255)  # Main rods in green, others in cyan
                thickness = 3 if i < 2 else 2
                cv2.line(frame, (x1, y1), (x2, y2), color, thickness)
        
        # Calculate angles
        disk_angle = 0
        pendulum_angle = 0
        
        if disk_rod_line is not None:
            disk_angle = self._calculate_line_angle(disk_rod_line)
            cv2.putText(frame, f'Disk Rod: {disk_angle:.1f}°', (10, 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        
        if pendulum_rod_line is not None:
            pendulum_angle = self._calculate_line_angle(pendulum_rod_line)
            cv2.putText(frame, f'Pendulum Rod: {pendulum_angle:.1f}°', (10, 60), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        
        cv2.putText(frame, f'Lines detected: {len(all_lines)}', (10, 90), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Show edge detection overlay
        edges_colored = cv2.cvtColor(edges, cv2.COLOR_GRAY2BGR)
        frame = cv2.addWeighted(frame, 0.8, edges_colored, 0.2, 0)
        
        # Update results
        self.results['edge_detection'] = {
            'disk_angle': disk_angle,
            'pendulum_angle': pendulum_angle,
            'disk_rod_line': disk_rod_line,
            'pendulum_rod_line': pendulum_rod_line,
            'total_lines': len(all_lines)
        }
        
        return frame
    
    def _find_color_blob(self, hsv, color):
        """Find the center of a color blob"""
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
        """Calculate angle between two points in degrees"""
        dx = point2[0] - point1[0]
        dy = point2[1] - point1[1]
        angle = np.arctan2(dy, dx) * 180 / np.pi
        return angle % 360
    
    def _calculate_line_angle(self, line):
        """Calculate angle of a line in degrees"""
        x1, y1, x2, y2 = line
        dx = x2 - x1
        dy = y2 - y1
        angle = np.arctan2(dy, dx) * 180 / np.pi
        return angle % 360
    
    def _line_length(self, line):
        """Calculate length of a line"""
        x1, y1, x2, y2 = line
        return np.sqrt((x2 - x1)**2 + (y2 - y1)**2)
    
    def _filter_rod_lines(self, lines, frame_shape):
        """Filter lines to find rod-like structures"""
        height, width = frame_shape[:2]
        filtered_lines = []
        
        for line in lines:
            x1, y1, x2, y2 = line[0]
            
            # Filter by length
            length = self._line_length([x1, y1, x2, y2])
            if length < self.edge_params['min_line_length']:
                continue
            
            # Filter by angle (exclude nearly horizontal/vertical lines if needed)
            angle = abs(self._calculate_line_angle([x1, y1, x2, y2]))
            
            # Add more filtering criteria as needed
            filtered_lines.append([x1, y1, x2, y2])
        
        return filtered_lines
    
    def run_web_interface(self, host='0.0.0.0', port=5000, debug=False):
        """Start the web interface"""
        self.app.run(host=host, port=port, debug=debug)

# HTML Templates
INDEX_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Pendulum Vision System</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 40px; background-color: #f5f5f5; }
        .container { max-width: 1000px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        h1 { color: #333; text-align: center; }
        
        .upload-section { background: #f8f9fa; padding: 20px; border-radius: 8px; margin: 20px 0; border: 2px dashed #dee2e6; text-align: center; }
        .upload-section.dragover { border-color: #007bff; background: #e3f2fd; }
        
        .file-input-wrapper { position: relative; display: inline-block; }
        .file-input { position: absolute; left: -9999px; }
        .file-input-button { display: inline-block; padding: 12px 24px; background: #007bff; color: white; border-radius: 5px; cursor: pointer; transition: background 0.3s; }
        .file-input-button:hover { background: #0056b3; }
        
        .frames-section { margin: 30px 0; }
        .frames-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 15px; }
        .frame-card { border: 1px solid #ddd; border-radius: 8px; padding: 15px; background: #f9f9f9; text-align: center; }
        .frame-card.selected { border-color: #007bff; background: #e3f2fd; }
        .frame-card h4 { margin: 0 0 10px 0; color: #333; }
        .frame-actions { margin-top: 10px; }
        
        .method-section { margin: 30px 0; }
        .method-card { border: 1px solid #ddd; margin: 20px 0; padding: 20px; border-radius: 8px; background: #f9f9f9; }
        .method-card h3 { margin-top: 0; color: #2c3e50; }
        .method-card.disabled { opacity: 0.5; }
        
        .btn { display: inline-block; padding: 10px 20px; margin: 5px; border: none; border-radius: 5px; cursor: pointer; text-decoration: none; transition: all 0.3s; }
        .btn-primary { background: #007bff; color: white; }
        .btn-primary:hover { background: #0056b3; }
        .btn-success { background: #28a745; color: white; }
        .btn-success:hover { background: #1e7e34; }
        .btn-danger { background: #dc3545; color: white; }
        .btn-danger:hover { background: #c82333; }
        .btn:disabled { opacity: 0.5; cursor: not-allowed; }
        
        .description { margin: 15px 0; line-height: 1.6; }
        .status { text-align: center; color: #666; margin: 20px 0; }
        
        .progress { width: 100%; height: 4px; background: #e9ecef; border-radius: 2px; overflow: hidden; display: none; }
        .progress-bar { height: 100%; background: #007bff; transition: width 0.3s; }
    </style>
</head>
<body>
    <div class="container">
        <h1>📷 Pendulum Vision System</h1>
        
        <!-- Upload Section -->
        <div class="upload-section" id="uploadSection">
            <h3>📁 Upload Frame Images</h3>
            <p>Drag and drop images here, or click to select files</p>
            <div class="file-input-wrapper">
                <input type="file" id="fileInput" class="file-input" multiple accept="image/*">
                <label for="fileInput" class="file-input-button">Choose Files</label>
            </div>
            <div class="progress" id="uploadProgress">
                <div class="progress-bar" id="progressBar"></div>
            </div>
            <p><small>Supported formats: PNG, JPG, JPEG, GIF, BMP, TIFF</small></p>
        </div>
        
        <!-- Frames Section -->
        <div class="frames-section">
            <h3>🖼️ Uploaded Frames</h3>
            <div id="framesGrid" class="frames-grid">
                {% if frames %}
                    {% for frame in frames %}
                    <div class="frame-card" data-frame-id="{{ frame.id }}">
                        <h4>{{ frame.name }}</h4>
                        <div class="frame-actions">
                            <button class="btn btn-success" onclick="selectFrame('{{ frame.id }}')">Select</button>
                            <button class="btn btn-danger" onclick="deleteFrame('{{ frame.id }}')">Delete</button>
                        </div>
                    </div>
                    {% endfor %}
                {% else %}
                    <p class="status">No frames uploaded yet</p>
                {% endif %}
            </div>
        </div>
        
        <!-- Vision Methods Section -->
        <div class="method-section">
            <h3>🔬 Vision Analysis Methods</h3>
            <p class="status" id="methodStatus">Please select a frame first</p>
            
            <div class="method-card disabled" id="colorMethod">
                <h3>🎨 Color Detection Method</h3>
                <div class="description">
                    Detects three colored markers:
                    <ul>
                        <li><strong style="color: red;">Red</strong> - Center of rotating disk</li>
                        <li><strong style="color: green;">Green</strong> - Pendulum connection point</li>
                        <li><strong style="color: blue;">Blue</strong> - Pendulum tip</li>
                    </ul>
                    Calculates disk and pendulum angles from marker positions.
                </div>
                <a href="/color_detection" class="btn btn-primary" id="colorBtn" disabled>Analyze with Color Detection</a>
            </div>
            
            <div class="method-card disabled" id="edgeMethod">
                <h3>🔍 Edge Detection Method</h3>
                <div class="description">
                    Uses Canny edge detection and Hough line transform to find:
                    <ul>
                        <li>Pendulum rod edges</li>
                        <li>Printed rod on disk edges</li>
                    </ul>
                    Calculates angles from detected line orientations.
                </div>
                <a href="/edge_detection" class="btn btn-primary" id="edgeBtn" disabled>Analyze with Edge Detection</a>
            </div>
        </div>
    </div>

    <script>
        let selectedFrameId = null;
        
        // File upload handling
        const fileInput = document.getElementById('fileInput');
        const uploadSection = document.getElementById('uploadSection');
        const uploadProgress = document.getElementById('uploadProgress');
        const progressBar = document.getElementById('progressBar');
        
        // Drag and drop
        uploadSection.addEventListener('dragover', (e) => {
            e.preventDefault();
            uploadSection.classList.add('dragover');
        });
        
        uploadSection.addEventListener('dragleave', (e) => {
            e.preventDefault();
            uploadSection.classList.remove('dragover');
        });
        
        uploadSection.addEventListener('drop', (e) => {
            e.preventDefault();
            uploadSection.classList.remove('dragover');
            const files = e.dataTransfer.files;
            uploadFiles(files);
        });
        
        fileInput.addEventListener('change', (e) => {
            uploadFiles(e.target.files);
        });
        
        function uploadFiles(files) {
            if (files.length === 0) return;
            
            uploadProgress.style.display = 'block';
            let completed = 0;
            
            Array.from(files).forEach((file, index) => {
                const formData = new FormData();
                formData.append('file', file);
                
                fetch('/upload_frame', {
                    method: 'POST',
                    body: formData
                })
                .then(response => response.json())
                .then(data => {
                    completed++;
                    const progress = (completed / files.length) * 100;
                    progressBar.style.width = progress + '%';
                    
                    if (data.success) {
                        addFrameToGrid(data.frame_id, data.filename);
                    } else {
                        console.error('Upload failed:', data.error);
                    }
                    
                    if (completed === files.length) {
                        setTimeout(() => {
                            uploadProgress.style.display = 'none';
                            progressBar.style.width = '0%';
                        }, 1000);
                    }
                })
                .catch(error => {
                    console.error('Upload error:', error);
                    completed++;
                });
            });
        }
        
        function addFrameToGrid(frameId, filename) {
            const framesGrid = document.getElementById('framesGrid');
            
            // Remove "no frames" message if it exists
            const statusMsg = framesGrid.querySelector('.status');
            if (statusMsg) statusMsg.remove();
            
            const frameCard = document.createElement('div');
            frameCard.className = 'frame-card';
            frameCard.setAttribute('data-frame-id', frameId);
            frameCard.innerHTML = `
                <h4>${filename}</h4>
                <div class="frame-actions">
                    <button class="btn btn-success" onclick="selectFrame('${frameId}')">Select</button>
                    <button class="btn btn-danger" onclick="deleteFrame('${frameId}')">Delete</button>
                </div>
            `;
            
            framesGrid.appendChild(frameCard);
        }
        
        function selectFrame(frameId) {
            fetch(`/select_frame/${frameId}`)
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        selectedFrameId = frameId;
                        updateFrameSelection();
                        enableMethods();
                    }
                })
                .catch(error => console.error('Selection error:', error));
        }
        
        function deleteFrame(frameId) {
            if (confirm('Are you sure you want to delete this frame?')) {
                fetch(`/delete_frame/${frameId}`)
                    .then(response => response.json())
                    .then(data => {
                        if (data.success) {
                            const frameCard = document.querySelector(`[data-frame-id="${frameId}"]`);
                            frameCard.remove();
                            
                            if (selectedFrameId === frameId) {
                                selectedFrameId = null;
                                disableMethods();
                            }
                            
                            // Check if no frames left
                            const remainingFrames = document.querySelectorAll('.frame-card').length;
                            if (remainingFrames === 0) {
                                const framesGrid = document.getElementById('framesGrid');
                                framesGrid.innerHTML = '<p class="status">No frames uploaded yet</p>';
                            }
                        }
                    })
                    .catch(error => console.error('Delete error:', error));
            }
        }
        
        function updateFrameSelection() {
            // Remove previous selection
            document.querySelectorAll('.frame-card').forEach(card => {
                card.classList.remove('selected');
            });
            
            // Add selection to current frame
            if (selectedFrameId) {
                const selectedCard = document.querySelector(`[data-frame-id="${selectedFrameId}"]`);
                if (selectedCard) selectedCard.classList.add('selected');
            }
        }
        
        function enableMethods() {
            document.getElementById('methodStatus').textContent = 'Frame selected - Choose analysis method:';
            document.getElementById('colorMethod').classList.remove('disabled');
            document.getElementById('edgeMethod').classList.remove('disabled');
            document.getElementById('colorBtn').removeAttribute('disabled');
            document.getElementById('edgeBtn').removeAttribute('disabled');
        }
        
        function disableMethods() {
            document.getElementById('methodStatus').textContent = 'Please select a frame first';
            document.getElementById('colorMethod').classList.add('disabled');
            document.getElementById('edgeMethod').classList.add('disabled');
            document.getElementById('colorBtn').setAttribute('disabled', 'true');
            document.getElementById('edgeBtn').setAttribute('disabled', 'true');
        }
    </script>
</body>
</html>
'''

COLOR_DETECTION_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Color Detection - Pendulum Vision</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; background: white; padding: 20px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .image-container { text-align: center; margin: 20px 0; }
        .image-container img { max-width: 100%; max-height: 600px; border: 2px solid #ddd; border-radius: 8px; }
        .controls { display: flex; gap: 20px; margin: 20px 0; }
        .control-group { flex: 1; border: 1px solid #ddd; padding: 15px; border-radius: 8px; }
        .slider-group { margin: 10px 0; }
        .slider-group label { display: block; margin-bottom: 5px; font-weight: bold; }
        .slider-group input { width: 100%; }
        .results { background: #e8f4fd; padding: 15px; border-radius: 8px; margin: 20px 0; }
        .btn { padding: 10px 20px; background: #3498db; color: white; border: none; border-radius: 5px; cursor: pointer; margin: 5px; }
        .btn:hover { background: #2980b9; }
        .back-btn { background: #95a5a6; }
        .back-btn:hover { background: #7f8c8d; }
        .frame-info { background: #f8f9fa; padding: 10px; border-radius: 5px; margin: 10px 0; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🎨 Color Detection Method</h1>
        <a href="/" class="btn back-btn">← Back to Main</a>
        
        <div class="frame-info">
            <strong>Current Frame:</strong> <span id="currentFrameName">None selected</span>
        </div>
        
        <div class="image-container">
            <img id="processedImage" src="" alt="No frame selected">
        </div>
        
        <div class="results">
            <h3>📊 Results</h3>
            <p><strong>Disk Angle:</strong> <span id="diskAngle">0°</span></p>
            <p><strong>Pendulum Angle:</strong> <span id="pendulumAngle">0°</span></p>
            <p><strong>Detection Status:</strong> <span id="detectionStatus">No frame loaded</span></p>
        </div>
        
        <div class="controls">
            <div class="control-group">
                <h4 style="color: red;">🔴 Red Color Range</h4>
                <div class="slider-group">
                    <label>Hue Low 1: <span id="redHueLow1Val">0</span></label>
                    <input type="range" id="redHueLow1" min="0" max="179" value="0">
                </div>
                <div class="slider-group">
                    <label>Hue High 1: <span id="redHueHigh1Val">10</span></label>
                    <input type="range" id="redHueHigh1" min="0" max="179" value="10">
                </div>
                <div class="slider-group">
                    <label>Hue Low 2: <span id="redHueLow2Val">170</span></label>
                    <input type="range" id="redHueLow2" min="0" max="179" value="170">
                </div>
                <div class="slider-group">
                    <label>Hue High 2: <span id="redHueHigh2Val">179</span></label>
                    <input type="range" id="redHueHigh2" min="0" max="179" value="179">
                </div>
            </div>
            
            <div class="control-group">
                <h4 style="color: green;">🟢 Green Color Range</h4>
                <div class="slider-group">
                    <label>Hue Low: <span id="greenHueLowVal">40</span></label>
                    <input type="range" id="greenHueLow" min="0" max="179" value="40">
                </div>
                <div class="slider-group">
                    <label>Hue High: <span id="greenHueHighVal">80</span></label>
                    <input type="range" id="greenHueHigh" min="0" max="179" value="80">
                </div>
            </div>
            
            <div class="control-group">
                <h4 style="color: blue;">🔵 Blue Color Range</h4>
                <div class="slider-group">
                    <label>Hue Low: <span id="blueHueLowVal">100</span></label>
                    <input type="range" id="blueHueLow" min="0" max="179" value="100">
                </div>
                <div class="slider-group">
                    <label>Hue High: <span id="blueHueHighVal">130</span></label>
                    <input type="range" id="blueHueHigh" min="0" max="179" value="130">
                </div>
            </div>
        </div>
        
        <div style="text-align: center;">
            <button class="btn" onclick="updateColorParams()">Update Parameters</button>
            <button class="btn" onclick="processFrame()">Process Frame</button>
        </div>
    </div>

    <script>
        function processFrame() {
            fetch('/get_frame/color')
                .then(response => response.json())
                .then(data => {
                    if (data.error) {
                        alert(data.error);
                        return;
                    }
                    
                    if (data.frame) {
                        document.getElementById('processedImage').src = 'data:image/jpeg;base64,' + data.frame;
                    }
                    
                    if (data.frame_info && data.frame_info.name) {
                        document.getElementById('currentFrameName').textContent = data.frame_info.name;
                    }
                    
                    if (data.results) {
                        document.getElementById('diskAngle').textContent = data.results.disk_angle.toFixed(1) + '°';
                        document.getElementById('pendulumAngle').textContent = data.results.pendulum_angle.toFixed(1) + '°';
                        
                        let status = 'Detected: ';
                        if (data.results.red_center) status += 'Red ';
                        if (data.results.green_center) status += 'Green ';
                        if (data.results.blue_center) status += 'Blue ';
                        if (status === 'Detected: ') status = 'No colors detected';
                        
                        document.getElementById('detectionStatus').textContent = status;
                    }
                })
                .catch(error => console.error('Error:', error));
        }

        function updateColorParams() {
            const params = {
                type: 'color',
                red: {
                    lower1: [parseInt(document.getElementById('redHueLow1').value), 120, 70],
                    upper1: [parseInt(document.getElementById('redHueHigh1').value), 255, 255],
                    lower2: [parseInt(document.getElementById('redHueLow2').value), 120, 70],
                    upper2: [parseInt(document.getElementById('redHueHigh2').value), 255, 255]
                },
                green: {
                    lower: [parseInt(document.getElementById('greenHueLow').value), 120, 70],
                    upper: [parseInt(document.getElementById('greenHueHigh').value), 255, 255]
                },
                blue: {
                    lower: [parseInt(document.getElementById('blueHueLow').value), 120, 70],
                    upper: [parseInt(document.getElementById('blueHueHigh').value), 255, 255]
                }
            };

            fetch('/update_params', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(params)
            })
            .then(() => processFrame()); // Auto-process after updating params
        }

        // Update slider value displays
        document.querySelectorAll('input[type="range"]').forEach(slider => {
            slider.addEventListener('input', function() {
                document.getElementById(this.id + 'Val').textContent = this.value;
            });
        });

        // Auto-process on slider change
        document.querySelectorAll('input[type="range"]').forEach(slider => {
            slider.addEventListener('change', updateColorParams);
        });

        // Process frame on page load
        processFrame();
    </script>
</body>
</html>
'''

EDGE_DETECTION_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Edge Detection - Pendulum Vision</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; background: white; padding: 20px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .image-container { text-align: center; margin: 20px 0; }
        .image-container img { max-width: 100%; max-height: 600px; border: 2px solid #ddd; border-radius: 8px; }
        .controls { display: flex; gap: 20px; margin: 20px 0; }
        .control-group { flex: 1; border: 1px solid #ddd; padding: 15px; border-radius: 8px; }
        .slider-group { margin: 10px 0; }
        .slider-group label { display: block; margin-bottom: 5px; font-weight: bold; }
        .slider-group input { width: 100%; }
        .results { background: #e8f4fd; padding: 15px; border-radius: 8px; margin: 20px 0; }
        .btn { padding: 10px 20px; background: #3498db; color: white; border: none; border-radius: 5px; cursor: pointer; margin: 5px; }
        .btn:hover { background: #2980b9; }
        .back-btn { background: #95a5a6; }
        .back-btn:hover { background: #7f8c8d; }
        .frame-info { background: #f8f9fa; padding: 10px; border-radius: 5px; margin: 10px 0; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🔍 Edge Detection Method</h1>
        <a href="/" class="btn back-btn">← Back to Main</a>
        
        <div class="frame-info">
            <strong>Current Frame:</strong> <span id="currentFrameName">None selected</span>
        </div>
        
        <div class="image-container">
            <img id="processedImage" src="" alt="No frame selected">
        </div>
        
        <div class="results">
            <h3>📊 Results</h3>
            <p><strong>Disk Rod Angle:</strong> <span id="diskAngle">0°</span></p>
            <p><strong>Pendulum Rod Angle:</strong> <span id="pendulumAngle">0°</span></p>
            <p><strong>Lines Detected:</strong> <span id="linesDetected">0</span></p>
        </div>
        
        <div class="controls">
            <div class="control-group">
                <h4>🎛️ Canny Edge Detection</h4>
                <div class="slider-group">
                    <label>Low Threshold: <span id="cannyLowVal">50</span></label>
                    <input type="range" id="cannyLow" min="10" max="200" value="50">
                </div>
                <div class="slider-group">
                    <label>High Threshold: <span id="cannyHighVal">150</span></label>
                    <input type="range" id="cannyHigh" min="50" max="300" value="150">
                </div>
            </div>
            
            <div class="control-group">
                <h4>📏 Hough Line Transform</h4>
                <div class="slider-group">
                    <label>Threshold: <span id="houghThresholdVal">80</span></label>
                    <input type="range" id="houghThreshold" min="30" max="200" value="80">
                </div>
                <div class="slider-group">
                    <label>Min Line Length: <span id="minLineLengthVal">50</span></label>
                    <input type="range" id="minLineLength" min="20" max="150" value="50">
                </div>
                <div class="slider-group">
                    <label>Max Line Gap: <span id="maxLineGapVal">10</span></label>
                    <input type="range" id="maxLineGap" min="5" max="50" value="10">
                </div>
            </div>
        </div>
        
        <div style="text-align: center;">
            <button class="btn" onclick="updateEdgeParams()">Update Parameters</button>
            <button class="btn" onclick="processFrame()">Process Frame</button>
        </div>
    </div>

    <script>
        function processFrame() {
            fetch('/get_frame/edge')
                .then(response => response.json())
                .then(data => {
                    if (data.error) {
                        alert(data.error);
                        return;
                    }
                    
                    if (data.frame) {
                        document.getElementById('processedImage').src = 'data:image/jpeg;base64,' + data.frame;
                    }
                    
                    if (data.frame_info && data.frame_info.name) {
                        document.getElementById('currentFrameName').textContent = data.frame_info.name;
                    }
                    
                    if (data.results) {
                        document.getElementById('diskAngle').textContent = data.results.disk_angle.toFixed(1) + '°';
                        document.getElementById('pendulumAngle').textContent = data.results.pendulum_angle.toFixed(1) + '°';
                        document.getElementById('linesDetected').textContent = data.results.total_lines || 0;
                    }
                })
                .catch(error => console.error('Error:', error));
        }

        function updateEdgeParams() {
            const params = {
                type: 'edge',
                params: {
                    canny_low: parseInt(document.getElementById('cannyLow').value),
                    canny_high: parseInt(document.getElementById('cannyHigh').value),
                    hough_threshold: parseInt(document.getElementById('houghThreshold').value),
                    min_line_length: parseInt(document.getElementById('minLineLength').value),
                    max_line_gap: parseInt(document.getElementById('maxLineGap').value)
                }
            };

            fetch('/update_params', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(params)
            })
            .then(() => processFrame()); // Auto-process after updating params
        }

        // Update slider value displays
        document.querySelectorAll('input[type="range"]').forEach(slider => {
            slider.addEventListener('input', function() {
                document.getElementById(this.id + 'Val').textContent = this.value;
            });
        });

        // Auto-process on slider change
        document.querySelectorAll('input[type="range"]').forEach(slider => {
            slider.addEventListener('change', updateEdgeParams);
        });

        // Process frame on page load
        processFrame();
    </script>
</body>
</html>
'''

# Example usage
if __name__ == "__main__":
    # Create and run the vision system
    vision_system = PendulumVisionSystem()
    
    print("Starting Pendulum Vision System...")
    print("Access the web interface at: http://localhost:5000")
    print("Upload some test images and select them for analysis")
    print("Press Ctrl+C to stop")
    
    try:
        vision_system.run_web_interface(host='0.0.0.0', port=5000, debug=False)
    except KeyboardInterrupt:
        print("\nShutting down...")