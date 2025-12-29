"""
Instagram Bot V2 - Direct URL Navigation
=========================================
More reliable approach:
1. Go directly to profile URL (no searching!)
2. Find Follow button by its BLUE color (reliable)
3. Click Message button next to it
4. Send message

Usage:
    python3 instagram_bot_v2.py
"""

import pyautogui
import time
import random
import cv2
import numpy as np
import mss
import subprocess
import pytesseract

# ==============================================================================
# CONFIGURATION
# ==============================================================================

TARGET_USERNAME = "kourtneykardash"
MESSAGE_TEXT = """Hi Kourtney! 💗 I hope you're having a beautiful day. I'm reaching out because my partner and I just launched a clean-beauty lip gloss called Lumé SilkTint — a vegan, non-sticky gloss that shifts color based on your natural pH. It gives this super soft, glassy finish without feeling heavy, and we formulated it with plum seed oil + ceramides for real hydration.

We've been inspired by how you champion wellness-driven beauty, and we'd be honored to send you a custom shade pack if you're open to trying it. No pressure at all — just wanted to share something we've been building with a lot of love. ✨

Thank you for everything you put into the beauty space! 💕"""
PROFILE_URL = f"https://www.instagram.com/{TARGET_USERNAME}/"

# ==============================================================================
# HELPERS
# ==============================================================================

def log(step, msg):
    print(f"[Step {step}] {msg}")

def human_delay(min_s=0.8, max_s=1.5):
    time.sleep(random.uniform(min_s, max_s))

def type_human(text):
    """Type text character by character (for messages)."""
    for char in text:
        pyautogui.press(char) if len(char) == 1 and char.isalnum() else pyautogui.write(char)
        time.sleep(random.uniform(0.03, 0.08))

def copy_to_clipboard(text):
    """Copy text to clipboard (macOS)."""
    process = subprocess.Popen(['pbcopy'], stdin=subprocess.PIPE)
    process.communicate(text.encode('utf-8'))

def paste_from_clipboard():
    """Paste from clipboard using Cmd+V."""
    pyautogui.hotkey("command", "v")
    time.sleep(0.1)

def countdown(sec):
    print(f"\nStarting in {sec} seconds - switch to your browser!")
    for i in range(sec, 0, -1):
        print(f"  {i}...")
        time.sleep(1)
    print("  GO!\n")

def capture_screen():
    """Capture screen as numpy array."""
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        screenshot = np.array(sct.grab(monitor))
        return screenshot, monitor["width"], monitor["height"]

# ==============================================================================
# BROWSER ADDRESS BAR DETECTION
# ==============================================================================

def find_browser_address_bar():
    """
    Find the browser's address/URL bar using OpenCV.
    
    Better detection by understanding browser layout:
    - Tabs are at the VERY top (0-40px)
    - Address bar is BELOW tabs (40-90px from top)
    - Address bar is CENTERED (not at edges)
    - Address bar has a rounded rectangle shape with border
    
    Returns (x, y) center of address bar, or None.
    """
    screenshot, screen_w, screen_h = capture_screen()
    
    # IMPORTANT: Address bar is BELOW the tab bar
    # Tabs: ~0-40px from top
    # Address bar region: ~40-100px from top
    toolbar_top = 35
    toolbar_bottom = 100
    toolbar_region = screenshot[toolbar_top:toolbar_bottom, :, :]
    
    # Convert to grayscale
    gray = cv2.cvtColor(toolbar_region, cv2.COLOR_BGRA2GRAY)
    
    # Use edge detection to find the address bar outline
    edges = cv2.Canny(gray, 50, 150)
    
    # Dilate edges to connect nearby lines
    kernel = np.ones((2, 2), np.uint8)
    edges = cv2.dilate(edges, kernel, iterations=1)
    
    # Find contours
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    candidates = []
    
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        
        # Address bar characteristics:
        # 1. Wide: 30-70% of screen width (not full width like a toolbar)
        # 2. Height: 25-45 pixels
        # 3. Centered: x position is roughly in the middle third of screen
        # 4. Aspect ratio > 10
        
        aspect_ratio = w / h if h > 0 else 0
        center_x = x + w // 2
        
        is_centered = screen_w * 0.2 < center_x < screen_w * 0.8
        is_right_width = screen_w * 0.25 < w < screen_w * 0.75
        is_right_height = 20 < h < 50
        is_wide_shape = aspect_ratio > 8
        
        if is_centered and is_right_width and is_right_height and is_wide_shape:
            # Score: prefer wider, more centered bars
            center_score = 1 - abs(center_x - screen_w/2) / (screen_w/2)
            width_score = w / screen_w
            score = center_score * 0.4 + width_score * 0.6
            candidates.append((x, y + toolbar_top, w, h, score))
    
    if candidates:
        # Pick the best scoring candidate
        best = max(candidates, key=lambda c: c[4])
        x, y, w, h, score = best
        
        # Return center point
        center_x = x + w // 2
        center_y = y + h // 2
        
        print(f"         [DEBUG] Found address bar: ({center_x}, {center_y}), size {w}x{h}, score {score:.2f}")
        return (center_x, center_y)
    
    # Method 2: Look for white/light input field in toolbar region
    print("         [DEBUG] Edge detection failed, trying color detection...")
    
    _, thresh = cv2.threshold(gray, 220, 255, cv2.THRESH_BINARY)
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        center_x = x + w // 2
        
        # Light colored, wide, centered rectangle
        if (screen_w * 0.25 < w < screen_w * 0.7 and
            20 < h < 45 and
            screen_w * 0.25 < center_x < screen_w * 0.75):
            
            center_y = y + toolbar_top + h // 2
            print(f"         [DEBUG] Found via color: ({center_x}, {center_y})")
            return (center_x, center_y)
    
    # Fallback: Known typical position
    # Chrome/Safari: address bar is centered, about 60px from top
    fallback_x = screen_w // 2
    fallback_y = 65
    print(f"         [DEBUG] Using fallback position: ({fallback_x}, {fallback_y})")
    return (fallback_x, fallback_y)


# ==============================================================================
# OCR TEXT SCANNING (Find buttons by their text labels)
# ==============================================================================

def find_text_on_screen(target_text, screenshot=None):
    """
    Find text on screen using OCR (pytesseract).
    Returns (x, y, width, height) or None.
    """
    if screenshot is None:
        screenshot, _, _ = capture_screen()
    
    # Convert BGRA to RGB for pytesseract
    rgb = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2RGB)
    
    # Get OCR data with bounding boxes
    data = pytesseract.image_to_data(rgb, output_type=pytesseract.Output.DICT)
    
    target_lower = target_text.lower()
    
    n_boxes = len(data['text'])
    for i in range(n_boxes):
        text = data['text'][i].strip()
        if not text:
            continue
        
        # Check for match (case insensitive)
        if target_lower in text.lower() or text.lower() in target_lower:
            conf = int(data['conf'][i])
            if conf > 20:  # Low threshold for dark themes
                x = data['left'][i]
                y = data['top'][i]
                w = data['width'][i]
                h = data['height'][i]
                
                center_x = x + w // 2
                center_y = y + h // 2
                
                print(f"         [OCR] Found '{text}' at ({center_x}, {center_y}), conf={conf}%")
                return (center_x, center_y, w, h)
    
    return None


def find_all_text_on_screen(target_text, screenshot=None):
    """
    Find ALL occurrences of text on screen.
    Returns list of (x, y, width, height) tuples.
    """
    if screenshot is None:
        screenshot, _, _ = capture_screen()
    
    rgb = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2RGB)
    data = pytesseract.image_to_data(rgb, output_type=pytesseract.Output.DICT)
    
    target_lower = target_text.lower()
    results = []
    
    n_boxes = len(data['text'])
    for i in range(n_boxes):
        text = data['text'][i].strip()
        if not text:
            continue
        
        if target_lower in text.lower() or text.lower() in target_lower:
            conf = int(data['conf'][i])
            if conf > 20:
                x = data['left'][i]
                y = data['top'][i]
                w = data['width'][i]
                h = data['height'][i]
                
                center_x = x + w // 2
                center_y = y + h // 2
                results.append((center_x, center_y, w, h, text, conf))
    
    return results


def find_follow_button():
    """
    Find the Follow button using OCR text scanning.
    """
    print("         [OCR] Scanning for 'Follow' text...")
    screenshot, screen_w, screen_h = capture_screen()
    
    # Find all "Follow" text on screen
    results = find_all_text_on_screen("Follow", screenshot)
    
    if results:
        # Filter: Follow button should be in upper portion of screen
        # and NOT in the sidebar (x > 200)
        profile_buttons = [r for r in results if r[1] < screen_h * 0.3 and r[0] > screen_w * 0.3]
        
        if profile_buttons:
            # Pick the one with highest confidence
            best = max(profile_buttons, key=lambda r: r[5])
            print(f"         [OCR] Found Follow button: '{best[4]}' at ({best[0]}, {best[1]})")
            return (best[0], best[1], best[2], best[3])
    
    print("         [OCR] Follow button not found via text scan")
    return None


def find_message_button():
    """
    Find the Message button using OCR text scanning.
    Scans fresh each time to get current coordinates.
    Uses image preprocessing for dark theme compatibility.
    """
    print("         [OCR] Scanning screen for 'Message' text...")
    
    # Capture fresh screenshot
    screenshot, screen_w, screen_h = capture_screen()
    
    # Convert to RGB
    rgb = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2RGB)
    
    # PREPROCESSING FOR DARK THEME:
    # 1. Convert to grayscale
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    
    # 2. Invert colors (makes light text on dark bg -> dark text on light bg)
    inverted = cv2.bitwise_not(gray)
    
    # 3. Increase contrast
    contrast = cv2.convertScaleAbs(inverted, alpha=1.5, beta=30)
    
    # 4. Apply threshold to make text sharper
    _, thresh = cv2.threshold(contrast, 100, 255, cv2.THRESH_BINARY)
    
    # Save preprocessed image for debugging
    cv2.imwrite("debug_preprocessed.png", thresh)
    print("         [OCR] Saved debug_preprocessed.png (preprocessed for OCR)")
    
    # Try OCR on multiple image versions
    images_to_try = [
        ("original", rgb),
        ("inverted", inverted),
        ("contrast", contrast),
        ("threshold", thresh)
    ]
    
    all_candidates = []
    
    for img_name, img in images_to_try:
        # Run OCR
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
        
        for i in range(len(data['text'])):
            text = data['text'][i].strip().lower()
            conf = int(data['conf'][i])
            
            if 'message' in text and conf > 5:
                x = data['left'][i]
                y = data['top'][i]
                w = data['width'][i]
                h = data['height'][i]
                center_x = x + w // 2
                center_y = y + h // 2
                
                print(f"         [OCR-{img_name}] Found '{data['text'][i]}' at ({center_x}, {center_y}), conf={conf}%")
                all_candidates.append((center_x, center_y, w, h, data['text'][i], conf, img_name))
    
    message_candidates = all_candidates
    
    if message_candidates:
        print(f"         [OCR] Total {len(message_candidates)} 'Message' candidates found")
        
        # Filter: NOT in sidebar (left 25%), NOT floating button at bottom right
        filtered = []
        for c in message_candidates:
            cx, cy = c[0], c[1]
            
            # Skip sidebar (left side)
            if cx < screen_w * 0.25:
                print(f"         [OCR] Skipping ({cx}, {cy}) - in sidebar")
                continue
            
            # Skip floating Messages button (bottom right corner)
            if cx > screen_w * 0.8 and cy > screen_h * 0.7:
                print(f"         [OCR] Skipping ({cx}, {cy}) - floating button")
                continue
            
            filtered.append(c)
        
        if filtered:
            # Pick the one in the profile header area (upper portion, highest confidence)
            # Sort by Y position (top of screen first) then by confidence
            filtered.sort(key=lambda c: (c[1], -c[5]))
            best = filtered[0]
            
            print(f"         [OCR] ✓ Selected Message button at ({best[0]}, {best[1]})")
            
            # Save debug image with marker
            debug_img = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)
            cv2.circle(debug_img, (best[0], best[1]), 20, (0, 0, 255), 3)
            cv2.putText(debug_img, "CLICK HERE", (best[0] + 25, best[1]), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            cv2.imwrite("debug_message_button.png", debug_img)
            print("         [OCR] Saved debug_message_button.png")
            
            return (best[0], best[1], best[2], best[3])
    
    # Not found - save debug image showing all detected text
    print("         [OCR] Message button not found!")
    debug_img = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)
    for i in range(len(data['text'])):
        text = data['text'][i].strip()
        conf = int(data['conf'][i])
        if text and conf > 30:
            x, y, w, h = data['left'][i], data['top'][i], data['width'][i], data['height'][i]
            cv2.rectangle(debug_img, (x, y), (x+w, y+h), (0, 255, 0), 1)
            cv2.putText(debug_img, text[:10], (x, y-5), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (0, 255, 0), 1)
    cv2.imwrite("debug_all_text.png", debug_img)
    print("         [OCR] Saved debug_all_text.png - check what OCR detected")
    
    return None


def analyze_profile_buttons():
    """
    Analyze the profile page and find both Follow and Message buttons using OCR.
    """
    print("         [OCR] Analyzing profile page for buttons...")
    
    screenshot, screen_w, screen_h = capture_screen()
    
    # Find Follow and Message buttons via text scanning
    follow = find_follow_button()
    message = find_message_button()
    
    # Debug: Save annotated screenshot
    debug_img = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)
    
    if follow:
        fx, fy, fw, fh = follow
        cv2.rectangle(debug_img, (fx - fw//2, fy - fh//2), (fx + fw//2, fy + fh//2), (0, 255, 0), 2)
        cv2.putText(debug_img, "FOLLOW", (fx - fw//2, fy - fh//2 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
    
    if message:
        mx, my, mw, mh = message
        cv2.rectangle(debug_img, (mx - mw//2, my - mh//2), (mx + mw//2, my + mh//2), (255, 0, 0), 2)
        cv2.putText(debug_img, "MESSAGE", (mx - mw//2, my - mh//2 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
    
    # Also show all detected text for debugging
    rgb = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2RGB)
    data = pytesseract.image_to_data(rgb, output_type=pytesseract.Output.DICT)
    
    for i in range(len(data['text'])):
        text = data['text'][i].strip()
        conf = int(data['conf'][i])
        if text and conf > 30:
            x, y, w, h = data['left'][i], data['top'][i], data['width'][i], data['height'][i]
            cv2.rectangle(debug_img, (x, y), (x+w, y+h), (100, 100, 100), 1)
    
    cv2.imwrite("debug_buttons.png", debug_img)
    print("         [OCR] Saved debug_buttons.png with all detected text")
    
    return {"follow": follow, "message": message}

# ==============================================================================
# MAIN BOT
# ==============================================================================

def run_bot():
    print("=" * 60)
    print("INSTAGRAM BOT V2 - Direct URL Navigation")
    print("=" * 60)
    print(f"Target: @{TARGET_USERNAME}")
    print(f"URL: {PROFILE_URL}")
    print(f"Message: {MESSAGE_TEXT}")
    print("=" * 60)
    
    countdown(5)
    
    # ─────────────────────────────────────────────────────────────
    # STEP 1: Open URL directly using macOS 'open' command
    # ─────────────────────────────────────────────────────────────
    log(1, f"Opening URL directly: {PROFILE_URL}")
    
    # Use macOS 'open' command - this is 100% reliable
    # Opens URL in the default browser, no clicking needed!
    subprocess.run(["open", PROFILE_URL])
    
    log(1, "Waiting for page to load...")
    human_delay(5.0, 6.0)
    
    # DO NOT click anywhere yet - we need to take screenshot first
    # Just wait for page to fully render
    log(1, "Page loaded. Taking screenshot to analyze buttons...")
    
    # ─────────────────────────────────────────────────────────────
    # STEP 2: Find Message button using OCR (skip Follow)
    # ─────────────────────────────────────────────────────────────
    log(2, "Using OCR to find Message button...")
    
    # Find Message button directly - don't click Follow
    message_pos = find_message_button()
    
    if message_pos:
        mx, my, mw, mh = message_pos
        log(2, f"Found Message button at ({mx}, {my})")
        
        # Click the Message button
        pyautogui.click(mx, my)
        log(2, "Clicked Message!")
        human_delay(2.5, 3.5)
    else:
        log(2, "Message button not found, saving debug screenshot...")
        # Save debug screenshot to see what's on screen
        screenshot, _, _ = capture_screen()
        debug_img = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)
        cv2.imwrite("debug_buttons.png", debug_img)
        log(2, "Check debug_buttons.png")
    
    # ─────────────────────────────────────────────────────────────
    # STEP 3: Type and send message
    # ─────────────────────────────────────────────────────────────
    log(3, f"Typing message: '{MESSAGE_TEXT}'")
    
    # Chat window should be open, type the message
    human_delay(1.0, 1.5)
    type_human(MESSAGE_TEXT)
    human_delay(0.3, 0.5)
    
    # Send with Enter
    pyautogui.press("enter")
    log(3, "Message sent!")
    
    print("\n" + "=" * 60)
    print("✓ COMPLETE!")
    print("=" * 60)


# ==============================================================================
# ENTRY
# ==============================================================================

if __name__ == "__main__":
    try:
        run_bot()
    except KeyboardInterrupt:
        print("\n\nAborted.")
    except Exception as e:
        print(f"\n\nError: {e}")
        import traceback
        traceback.print_exc()

