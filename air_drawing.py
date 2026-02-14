import cv2
import mediapipe as mp
import numpy as np
from collections import deque
from datetime import datetime

# MediaPipe initialization
mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils

# Canvas setup
canvas = None
overlay_canvas = None

# Color palette - BGR format
COLORS = {
    'RED': (0, 0, 255),
    'GREEN': (0, 255, 0),
    'BLUE': (255, 0, 0),
    'YELLOW': (0, 255, 255),
    'MAGENTA': (255, 0, 255),
    'CYAN': (255, 255, 0),
    'WHITE': (255, 255, 255),
    'BLACK': (0, 0, 0),
    'ORANGE': (0, 165, 255),
    'PURPLE': (255, 51, 153),
    'PINK': (203, 192, 255),
    'LIME': (0, 255, 128)
}

# Current settings
current_color = COLORS['RED']
current_color_name = 'RED'
brush_thickness = 5
eraser_mode = False
draw_mode = 'FREE'  # FREE, LINE, CIRCLE, RECTANGLE
rainbow_mode = False
neon_mode = False

# Background settings
bg_color = (0, 0, 0)  # Black background
show_palette = True

# Drawing state
is_drawing = False
prev_x, prev_y = 0, 0
start_x, start_y = 0, 0

# History for undo
stroke_history = []
current_stroke = []

# Rainbow color index
rainbow_hue = 0

# Button class for UI
class Button:
    def __init__(self, x, y, w, h, color, text, action):
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.color = color
        self.text = text
        self.action = action
        self.active = False
    
    def draw(self, frame):
        # Draw button background
        if self.active:
            cv2.rectangle(frame, (self.x-2, self.y-2), (self.x+self.w+2, self.y+self.h+2), (255, 255, 255), 2)
        cv2.rectangle(frame, (self.x, self.y), (self.x+self.w, self.y+self.h), self.color, -1)
        
        # Draw text
        font_scale = 0.4
        thickness = 1
        text_size = cv2.getTextSize(self.text, cv2.FONT_HERSHEY_SIMPLEX, font_scale, thickness)[0]
        text_x = self.x + (self.w - text_size[0]) // 2
        text_y = self.y + (self.h + text_size[1]) // 2
        cv2.putText(frame, self.text, (text_x, text_y), 
                   cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), thickness)
    
    def is_clicked(self, x, y):
        return self.x <= x <= self.x + self.w and self.y <= y <= self.y + self.h

def calculate_distance(point1, point2):
    """Calculate Euclidean distance between two points"""
    return np.sqrt((point1[0] - point2[0])**2 + (point1[1] - point2[1])**2)

def is_pinch_gesture(thumb_tip, index_tip, threshold=30):
    """Detect if thumb and index finger are pinched together"""
    distance = calculate_distance(thumb_tip, index_tip)
    return distance < threshold

def get_rainbow_color():
    """Get rainbow color based on hue"""
    global rainbow_hue
    rainbow_hue = (rainbow_hue + 5) % 180
    hsv_color = np.uint8([[[rainbow_hue, 255, 255]]])
    bgr_color = cv2.cvtColor(hsv_color, cv2.COLOR_HSV2BGR)[0][0]
    return tuple(map(int, bgr_color))

def draw_ui_panel(frame, buttons):
    """Draw control panel with buttons"""
    # Semi-transparent background for panel
    panel_height = 120
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (frame.shape[1], panel_height), (30, 30, 30), -1)
    cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)
    
    # Draw title
    cv2.putText(frame, "KAIF KOHLI 18", (20, 30), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    
    # Draw all buttons
    for button in buttons:
        button.draw(frame)
    
    # Draw current settings info
    info_y = 60
    cv2.putText(frame, f"Color: {current_color_name}", (20, info_y), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    cv2.putText(frame, f"Size: {brush_thickness}", (20, info_y + 20), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    cv2.putText(frame, f"Mode: {draw_mode}", (20, info_y + 40), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    
    # Draw status indicators
    status_x = frame.shape[1] - 200
    if eraser_mode:
        cv2.putText(frame, "ERASER ON", (status_x, 60), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    if rainbow_mode:
        cv2.putText(frame, "RAINBOW", (status_x, 85), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
    if neon_mode:
        cv2.putText(frame, "NEON GLOW", (status_x, 110), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 255), 2)

def create_buttons():
    """Create UI buttons"""
    buttons = []
    
    # Color buttons
    x_start = 200
    y_pos = 15
    button_size = 35
    spacing = 5
    
    color_names = ['RED', 'GREEN', 'BLUE', 'YELLOW', 'MAGENTA', 'CYAN', 'ORANGE', 'PINK']
    for i, color_name in enumerate(color_names):
        x = x_start + i * (button_size + spacing)
        buttons.append(Button(x, y_pos, button_size, button_size, 
                             COLORS[color_name], '', color_name))
    
    x_start = 200
    y_pos = 60
    button_width = 70
    button_height = 30
    
    tools = [
        ('ERASER', 'ERASER'),
        ('RAINBOW', 'RAINBOW'),
        ('NEON', 'NEON'),
        ('CLEAR', 'CLEAR'),
        ('SAVE', 'SAVE'),
        ('UNDO', 'UNDO')
    ]
    
    for i, (text, action) in enumerate(tools):
        x = x_start + i * (button_width + spacing)
        color = (100, 100, 100)
        buttons.append(Button(x, y_pos, button_width, button_height, color, text, action))
    
    # Size buttons
    x_start = 200
    y_pos = 95
    button_width = 50
    
    sizes = [('THIN', 3), ('MEDIUM', 7), ('THICK', 12), ('XL', 20)]
    for i, (text, size) in enumerate(sizes):
        x = x_start + i * (button_width + spacing)
        buttons.append(Button(x, y_pos, button_width, 20, (80, 80, 80), text, f'SIZE_{size}'))
    
    return buttons

def handle_button_click(buttons, x, y):
    """Handle button clicks"""
    global current_color, current_color_name, eraser_mode, brush_thickness
    global rainbow_mode, neon_mode, canvas, stroke_history, draw_mode
    
    for button in buttons:
        if button.is_clicked(x, y):
            action = button.action
            
            # Reset all button active states
            for b in buttons:
                b.active = False
            
            # Color selection
            if action in COLORS:
                current_color = COLORS[action]
                current_color_name = action
                eraser_mode = False
                rainbow_mode = False
                button.active = True
                
            # Tool actions
            elif action == 'ERASER':
                eraser_mode = not eraser_mode
                rainbow_mode = False
                button.active = eraser_mode
                
            elif action == 'RAINBOW':
                rainbow_mode = not rainbow_mode
                eraser_mode = False
                button.active = rainbow_mode
                
            elif action == 'NEON':
                neon_mode = not neon_mode
                button.active = neon_mode
                
            elif action == 'CLEAR':
                canvas = np.zeros_like(canvas)
                stroke_history.clear()
                
            elif action == 'SAVE':
                save_drawing()
                
            elif action == 'UNDO':
                if stroke_history:
                    stroke_history.pop()
                    redraw_canvas()
                    
            # Size selection
            elif action.startswith('SIZE_'):
                size = int(action.split('_')[1])
                brush_thickness = size
                button.active = True

def save_drawing():
    """Save the current drawing"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"air_drawing_{timestamp}.png"
    
    # Create a white background version
    save_canvas = canvas.copy()
    if bg_color == (0, 0, 0):  # If black background
        # Invert for better print quality
        save_canvas = cv2.bitwise_not(save_canvas)
    
    cv2.imwrite(filename, save_canvas)
    print(f"✅ Drawing saved as: {filename}")

def redraw_canvas():
    """Redraw canvas from history"""
    global canvas
    canvas = np.zeros_like(canvas)
    canvas[:] = bg_color
    
    for stroke in stroke_history:
        for i in range(len(stroke) - 1):
            pt1 = stroke[i]
            pt2 = stroke[i + 1]
            cv2.line(canvas, pt1[:2], pt2[:2], pt1[2], pt1[3])

def main():
    global canvas, is_drawing, prev_x, prev_y, current_stroke
    global rainbow_hue, overlay_canvas, start_x, start_y
    
    # Webcam setup
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    
    # Get frame dimensions
    ret, frame = cap.read()
    if ret:
        canvas = np.zeros_like(frame)
        canvas[:] = bg_color
        overlay_canvas = np.zeros_like(frame)
    
    # Create buttons
    buttons = create_buttons()
    
    # Initialize MediaPipe Hands
    with mp_hands.Hands(
        static_image_mode=False,
        max_num_hands=1,
        min_detection_confidence=0.7,
        min_tracking_confidence=0.7
    ) as hands:
        
        print("🎨 AIR DRAWING PRO - Enhanced Version!")
        print("=" * 50)
        print("✋ GESTURES:")
        print("   • Pinch (thumb + index) = Draw")
        print("   • Peace sign (2 fingers up) = Pointer mode")
        print("")
        print("🎨 FEATURES:")
        print("   • Multiple colors & rainbow mode")
        print("   • Adjustable brush sizes")
        print("   • Eraser & neon glow effects")
        print("   • Save & undo functionality")
        print("")
        print("⌨️  KEYBOARD:")
        print("   • 'c' = Clear canvas")
        print("   • 's' = Save drawing")
        print("   • 'q' = Quit")
        print("=" * 50)
        
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            
            # Flip horizontally for mirror effect
            frame = cv2.flip(frame, 1)
            h, w, c = frame.shape
            
            # Reset overlay canvas
            overlay_canvas = np.zeros_like(frame)
            
            # Convert BGR to RGB for MediaPipe
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # Process the frame
            results = hands.process(rgb_frame)
            
            # Draw hand landmarks and detect gestures
            if results.multi_hand_landmarks:
                for hand_landmarks in results.multi_hand_landmarks:
                    # Draw hand skeleton
                    mp_drawing.draw_landmarks(
                        frame, 
                        hand_landmarks, 
                        mp_hands.HAND_CONNECTIONS,
                        mp_drawing.DrawingSpec(color=(0, 255, 0), thickness=2, circle_radius=2),
                        mp_drawing.DrawingSpec(color=(255, 255, 255), thickness=1)
                    )
                    
                    # Get landmark positions
                    landmarks = hand_landmarks.landmark
                    
                    # Thumb tip (landmark 4)
                    thumb_tip = (int(landmarks[4].x * w), int(landmarks[4].y * h))
                    
                    # Index finger tip (landmark 8)
                    index_tip = (int(landmarks[8].x * w), int(landmarks[8].y * h))
                    
                    # Middle finger tip (landmark 12)
                    middle_tip = (int(landmarks[12].x * w), int(landmarks[12].y * h))
                    
                    # Check if clicking on buttons (when hand is in top area)
                    if index_tip[1] < 120:
                        # Pointer mode in UI area
                        cv2.circle(frame, index_tip, 12, (255, 255, 0), -1)
                        if is_pinch_gesture(thumb_tip, index_tip, threshold=35):
                            handle_button_click(buttons, index_tip[0], index_tip[1])
                            cv2.circle(frame, index_tip, 15, (0, 255, 255), 3)
                    
                    # Drawing area (below UI)
                    elif index_tip[1] > 130:
                        # Check pinch gesture for drawing
                        if is_pinch_gesture(thumb_tip, index_tip, threshold=40):
                            # Get current color
                            draw_color = current_color
                            if rainbow_mode:
                                draw_color = get_rainbow_color()
                            if eraser_mode:
                                draw_color = bg_color
                                brush_size = brush_thickness * 3
                            else:
                                brush_size = brush_thickness
                            
                            # Draw indicator circle at index fingertip
                            cv2.circle(frame, index_tip, brush_size, draw_color, 2)
                            cv2.circle(frame, index_tip, 3, (0, 255, 0), -1)
                            
                            # Drawing logic
                            if is_drawing and prev_x != 0 and prev_y != 0:
                                # Draw line on canvas
                                cv2.line(canvas, (prev_x, prev_y), index_tip, draw_color, brush_size)
                                
                                # Add to current stroke for undo
                                current_stroke.append((prev_x, prev_y, draw_color, brush_size))
                                
                                # Neon glow effect
                                if neon_mode and not eraser_mode:
                                    cv2.line(canvas, (prev_x, prev_y), index_tip, 
                                           (255, 255, 255), max(1, brush_size // 3))
                            
                            # Update previous position
                            prev_x, prev_y = index_tip
                            is_drawing = True
                            mode_text = "ERASING" if eraser_mode else "DRAWING"
                            cv2.putText(frame, mode_text, (10, 150), 
                                      cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
                        else:
                            if is_drawing and current_stroke:
                                stroke_history.append(current_stroke.copy())
                                current_stroke.clear()
                            
                            is_drawing = False
                            prev_x, prev_y = 0, 0
                            
                            cv2.circle(frame, index_tip, 10, (255, 100, 100), 2)
            
            frame_with_drawing = cv2.addWeighted(frame, 0.5, canvas, 0.5, 0)
            
            draw_ui_panel(frame_with_drawing, buttons)
            
            cv2.imshow('Air Drawing - Created by Kaif Kohli 18', frame_with_drawing)
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("👋 Quitting...")
                break
            elif key == ord('c'):
                print("🧹 Canvas cleared!")
                canvas = np.zeros_like(frame)
                canvas[:] = bg_color
                stroke_history.clear()
                current_stroke.clear()
            elif key == ord('s'):
                save_drawing()
    
    # Cleanup
    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()