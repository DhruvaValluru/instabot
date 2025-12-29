"""
Instagram Visual Automation - Search, Follow & Message
=======================================================
Uses OpenCV for SikuliX-style screen automation.

Target: Search for "meganskiendiel", follow, then message them.

SETUP:
1. Install dependencies:
   pip install -r requirements_visual.txt

2. Capture templates (one-time setup):
   python instagram_visual.py --capture

3. Run automation:
   python instagram_visual.py

"""

import sys
import time
import random
import argparse
from pathlib import Path

import cv2
import numpy as np
import mss
import pyautogui

# Try to import pytesseract for OCR
try:
    import pytesseract
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False
    print("WARNING: pytesseract not installed. OCR features disabled.")
    print("Install with: pip install pytesseract && brew install tesseract")

# Import our visual automation library
from visual_automation import (
    capture_template,
    capture_screen,
    find_on_screen,
    find_all_on_screen,
    wait_for,
    click,
    click_image,
    type_text,
    press_key,
    hotkey,
    move_to,
    debug_find,
    TEMPLATES_DIR
)

# ==============================================================================
# CONFIGURATION
# ==============================================================================

# Target account
TARGET_USERNAME = "meganskiendiel"
MESSAGE_TEXT = "Hey! 👋"

# Template filenames for Instagram UI elements
TEMPLATES = {
    # Navigation elements
    "search_icon": "ig_search_icon.png",         # Search icon in left sidebar
    "search_input": "ig_search_input.png",       # Search text input field
    
    # Profile page elements  
    "follow_button": "ig_follow_button.png",     # Blue "Follow" button
    "following_button": "ig_following_button.png", # "Following" button (already following)
    "message_button": "ig_message_button.png",   # "Message" button on profile
    
    # Chat/messaging elements
    "chat_icon": "ig_chat_icon.png",             # Messages/DM icon in nav
    "message_input": "ig_message_input.png",     # Text input in chat
    "send_button": "ig_send_button.png",         # Send message button
}

# Delays to seem more human-like
def human_delay(min_sec=1.0, max_sec=2.5):
    delay = random.uniform(min_sec, max_sec)
    time.sleep(delay)


# ==============================================================================
# OCR-BASED TEXT DETECTION (Layout-Independent!)
# ==============================================================================

def capture_screen_ocr():
    """Capture screen for OCR processing."""
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        screenshot = np.array(sct.grab(monitor))
        return screenshot, monitor["width"], monitor["height"]


def find_text_ocr(target_text, min_confidence=30, save_debug=False):
    """
    Find text on screen using OCR - works regardless of layout/style!
    
    Args:
        target_text: Text to find (e.g., "Message", "Follow")
        min_confidence: Minimum OCR confidence (0-100)
        save_debug: Save debug image showing where text was found
    
    Returns:
        List of (x, y, width, height, text, confidence) for all matches
    """
    if not OCR_AVAILABLE:
        print("   ⚠ OCR not available")
        return []
    
    screenshot, screen_w, screen_h = capture_screen_ocr()
    
    # Convert BGRA to RGB
    rgb = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2RGB)
    
    # Also create preprocessed versions for dark theme
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    inverted = cv2.bitwise_not(gray)
    
    # Try OCR on both original and inverted (for dark theme)
    results = []
    target_lower = target_text.lower()
    
    for img_name, img in [("original", rgb), ("inverted", inverted)]:
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
        
        for i in range(len(data['text'])):
            text = data['text'][i].strip()
            conf = int(data['conf'][i])
            
            if not text or conf < min_confidence:
                continue
            
            # Check if this text matches (case insensitive, partial match)
            if target_lower in text.lower():
                x = data['left'][i]
                y = data['top'][i]
                w = data['width'][i]
                h = data['height'][i]
                center_x = x + w // 2
                center_y = y + h // 2
                
                results.append((center_x, center_y, w, h, text, conf))
    
    # Remove duplicates (same position from different image versions)
    unique_results = []
    for r in results:
        is_dup = False
        for u in unique_results:
            if abs(r[0] - u[0]) < 30 and abs(r[1] - u[1]) < 30:
                is_dup = True
                # Keep higher confidence one
                if r[5] > u[5]:
                    unique_results.remove(u)
                    unique_results.append(r)
                break
        if not is_dup:
            unique_results.append(r)
    
    if save_debug and unique_results:
        debug_img = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)
        for cx, cy, w, h, text, conf in unique_results:
            cv2.rectangle(debug_img, (cx - w//2, cy - h//2), (cx + w//2, cy + h//2), (0, 255, 0), 2)
            cv2.putText(debug_img, f"{text} ({conf}%)", (cx - w//2, cy - h//2 - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        cv2.imwrite(str(TEMPLATES_DIR / f"debug_ocr_{target_text.lower()}.png"), debug_img)
    
    return unique_results


def find_button_by_text_ocr(button_text, exclude_sidebar=True, exclude_floating=True):
    """
    Find a button by its text label using OCR.
    Smart filtering to get the profile action button, not sidebar/floating ones.
    
    Args:
        button_text: Text on button (e.g., "Message", "Follow")
        exclude_sidebar: Skip results in left sidebar area
        exclude_floating: Skip floating buttons (bottom-right corner)
    
    Returns:
        (x, y) center coordinates of button, or None
    """
    if not OCR_AVAILABLE:
        print(f"   ⚠ OCR not available, can't find '{button_text}'")
        return None
    
    print(f"   [OCR] Scanning for '{button_text}' text...")
    
    # Get screen dimensions
    _, screen_w, screen_h = capture_screen_ocr()
    
    # Find all occurrences of the text
    results = find_text_ocr(button_text, min_confidence=20, save_debug=True)
    
    if not results:
        print(f"   [OCR] No '{button_text}' text found on screen")
        return None
    
    print(f"   [OCR] Found {len(results)} potential '{button_text}' locations")
    
    # Filter out unwanted locations
    filtered = []
    for cx, cy, w, h, text, conf in results:
        # Skip sidebar (left ~20% of screen)
        if exclude_sidebar and cx < screen_w * 0.20:
            print(f"   [OCR] Skipping ({cx}, {cy}) - in sidebar")
            continue
        
        # Skip floating Messages button (bottom-right corner)
        # This button is typically at y > 70% AND x > 75%
        if exclude_floating and cx > screen_w * 0.75 and cy > screen_h * 0.65:
            print(f"   [OCR] Skipping ({cx}, {cy}) - floating button")
            continue
        
        # Skip if too far down (below the fold, not profile header)
        if cy > screen_h * 0.45:
            print(f"   [OCR] Skipping ({cx}, {cy}) - below profile header")
            continue
        
        filtered.append((cx, cy, w, h, text, conf))
    
    if not filtered:
        print(f"   [OCR] No valid '{button_text}' button found after filtering")
        return None
    
    # Sort by: Y position first (prefer top), then X (prefer center-right where buttons are)
    # Profile buttons are typically in top-right area of profile section
    filtered.sort(key=lambda r: (r[1], -r[0]))  # Top first, then rightmost
    
    best = filtered[0]
    print(f"   [OCR] ✓ Selected '{button_text}' at ({best[0]}, {best[1]}) conf={best[5]}%")
    
    # Save debug image showing the selected button
    screenshot, _, _ = capture_screen_ocr()
    debug_img = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)
    cv2.circle(debug_img, (best[0], best[1]), 25, (0, 0, 255), 3)
    cv2.putText(debug_img, "CLICK HERE", (best[0] + 30, best[1] + 5), 
               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
    cv2.imwrite(str(TEMPLATES_DIR / f"debug_{button_text.lower()}_button.png"), debug_img)
    print(f"   [OCR] Debug image saved to templates/debug_{button_text.lower()}_button.png")
    
    return (best[0], best[1])


# ==============================================================================
# AUTOMATION STEPS
# ==============================================================================

def step1_click_search():
    """
    Step 1: Click the Search icon in the left sidebar.
    """
    print("\n[Step 1] Looking for Search icon...")
    
    match = wait_for(TEMPLATES["search_icon"], timeout=10, confidence=0.7)
    
    if match:
        print(f"   ✓ Found search icon at ({match.x}, {match.y})")
        print(f"   Confidence: {match.confidence:.1%}")
        click(match)
        human_delay(1.5, 2.5)
        return True
    else:
        print("   ✗ Could not find search icon")
        print("   Make sure Instagram is open and the left sidebar is visible")
        print("   Run: python instagram_visual.py --debug")
        return False


def step2_type_username(username: str):
    """
    Step 2: Type the username in the search field.
    """
    print(f"\n[Step 2] Typing username: {username}")
    
    # Wait for search panel to open
    human_delay(1.0, 1.5)
    
    # The search input should now be focused, but let's look for it
    match = find_on_screen(TEMPLATES["search_input"], confidence=0.6)
    if match:
        print(f"   Found search input, clicking...")
        click(match)
        human_delay(0.5, 1.0)
    
    # Type the username slowly like a human
    print(f"   Typing '{username}'...")
    for char in username:
        type_text(char, interval=0)
        time.sleep(random.uniform(0.05, 0.15))
    
    # Wait for search results to load
    print("   Waiting for search results...")
    human_delay(2.0, 3.0)
    return True


def step3_click_profile_result(username: str):
    """
    Step 3: Click on the profile from search results.
    
    Since we can't easily identify the exact result visually,
    we'll press Down arrow and Enter to select the first result.
    """
    print(f"\n[Step 3] Selecting '{username}' from results...")
    
    # Press Down to select first result, then Enter
    print("   Pressing Down arrow to select first result...")
    press_key("down")
    human_delay(0.5, 1.0)
    
    print("   Pressing Enter to open profile...")
    press_key("enter")
    
    # Wait for profile page to load
    print("   Waiting for profile to load...")
    human_delay(3.0, 4.0)
    return True


def step4_follow_account():
    """
    Step 4: Click the Follow button if not already following.
    """
    print("\n[Step 4] Looking for Follow button...")
    
    # First check if already following
    already_following = find_on_screen(TEMPLATES["following_button"], confidence=0.7)
    if already_following:
        print("   ✓ Already following this account!")
        return "already_following"
    
    # Look for Follow button
    match = wait_for(TEMPLATES["follow_button"], timeout=8, confidence=0.7)
    
    if match:
        print(f"   ✓ Found Follow button at ({match.x}, {match.y})")
        click(match)
        print("   Clicked Follow!")
        human_delay(2.0, 3.0)
        return "followed"
    else:
        print("   ✗ Could not find Follow button")
        print("   They might have a private account or button looks different")
        return "not_found"


def step5_click_message_button():
    """
    Step 5: Click the Message button on their profile.
    
    Uses OCR to find the "Message" text directly - works for ANY layout!
    No more template matching issues when Instagram changes the UI.
    """
    print("\n[Step 5] Looking for Message button...")
    
    # PRIMARY METHOD: OCR text detection (layout-independent!)
    if OCR_AVAILABLE:
        message_pos = find_button_by_text_ocr("Message")
        if message_pos:
            print(f"   ✓ Found Message button via OCR at {message_pos}")
            pyautogui.click(message_pos[0], message_pos[1])
            human_delay(2.0, 3.0)
            return True
    
    # FALLBACK 1: Template matching (if OCR failed or unavailable)
    print("   [Fallback] Trying template matching...")
    
    try:
        match = find_on_screen(TEMPLATES["message_button"], confidence=0.65)
        if match:
            # Sanity check: should be in upper portion of screen
            _, _, screen_h = capture_screen_ocr() if OCR_AVAILABLE else (None, None, 900)
            if match.y < screen_h * 0.45:
                print(f"   ✓ Found Message button at ({match.x}, {match.y})")
                click(match)
                human_delay(2.0, 3.0)
                return True
    except FileNotFoundError:
        pass
    
    print("   ✗ Could not find Message button")
    return False


def step6_send_message(message: str):
    """
    Step 6: Type and send a message.
    """
    print(f"\n[Step 6] Sending message...")
    
    # Wait for chat to load
    human_delay(1.5, 2.5)
    
    # Find message input
    match = wait_for(TEMPLATES["message_input"], timeout=10, confidence=0.65)
    
    if match:
        print("   ✓ Found message input field")
        click(match)
        human_delay(0.5, 1.0)
    else:
        # Try clicking in the lower portion of the screen where input usually is
        print("   Message input not found, trying to type anyway...")
    
    # Type the message
    print(f"   Typing message: '{message}'")
    for char in message:
        type_text(char, interval=0)
        time.sleep(random.uniform(0.02, 0.08))
    
    human_delay(0.5, 1.0)
    
    # Send with Enter
    print("   Pressing Enter to send...")
    press_key("enter")
    
    print("   ✓ Message sent!")
    human_delay(1.0, 2.0)
    return True


# ==============================================================================
# MAIN AUTOMATION FLOW
# ==============================================================================

def run_full_automation():
    """
    Full automation: Search -> Follow -> Message
    """
    print("\n" + "=" * 60)
    print("INSTAGRAM VISUAL AUTOMATION")
    print("=" * 60)
    print(f"Target Account: {TARGET_USERNAME}")
    print(f"Message: {MESSAGE_TEXT}")
    print(f"Templates: {TEMPLATES_DIR}")
    print("=" * 60)
    
    # Check required templates
    required = ["search_icon", "follow_button", "message_button", "message_input"]
    missing = []
    for key in required:
        path = TEMPLATES_DIR / TEMPLATES[key]
        if not path.exists():
            missing.append(TEMPLATES[key])
    
    if missing:
        print(f"\n⚠️  Missing templates: {missing}")
        print("\nRun first: python instagram_visual.py --capture")
        print("\nOr continue without templates (will use keyboard navigation)")
        response = input("\nContinue anyway? (y/n): ").strip().lower()
        if response != 'y':
            return False
    
    print("\n" + "-" * 60)
    print("Starting in 5 seconds...")
    print("Make sure Instagram is open in your browser!")
    print("-" * 60)
    
    for i in range(5, 0, -1):
        print(f"  {i}...")
        time.sleep(1)
    
    # =========================================
    # STEP 1: Click Search
    # =========================================
    if not step1_click_search():
        print("\n⚠️  Failed at Step 1. Trying keyboard shortcut...")
        # Instagram shortcut: Ctrl+K or just click and type
        hotkey("ctrl", "k")  # Opens search on some versions
        human_delay(1.0, 1.5)
    
    # =========================================
    # STEP 2: Type username
    # =========================================
    step2_type_username(TARGET_USERNAME)
    
    # =========================================
    # STEP 3: Select from results
    # =========================================
    step3_click_profile_result(TARGET_USERNAME)
    
    # =========================================
    # STEP 4: Follow
    # =========================================
    follow_result = step4_follow_account()
    
    # =========================================
    # STEP 5: Click Message button
    # =========================================
    if not step5_click_message_button():
        print("\n⚠️  Could not find Message button")
        print("   Profile might be private or UI different")
    
    # =========================================
    # STEP 6: Send message
    # =========================================
    step6_send_message(MESSAGE_TEXT)
    
    # =========================================
    # DONE
    # =========================================
    print("\n" + "=" * 60)
    print("✓ AUTOMATION COMPLETE!")
    print("=" * 60)
    print(f"   Account: {TARGET_USERNAME}")
    print(f"   Follow: {follow_result}")
    print(f"   Message: Sent '{MESSAGE_TEXT}'")
    print("=" * 60 + "\n")
    
    return True


# ==============================================================================
# CAPTURE MODE
# ==============================================================================

def capture_all_templates():
    """
    Interactive mode to capture all required templates.
    """
    print("\n" + "=" * 60)
    print("TEMPLATE CAPTURE MODE")
    print("=" * 60)
    print("""
    You'll capture screenshots of Instagram UI elements.
    For each element:
    1. Make sure Instagram is visible on screen
    2. Wait for countdown
    3. Click TOP-LEFT corner of the element
    4. Click BOTTOM-RIGHT corner of the element
    
    TIP: Capture a small, distinctive part of each element!
    """)
    
    templates_to_capture = [
        ("ig_search_icon.png", "SEARCH ICON (magnifying glass in left sidebar)"),
        ("ig_search_input.png", "SEARCH INPUT FIELD (where you type to search)"),
        ("ig_follow_button.png", "FOLLOW BUTTON (blue 'Follow' button on a profile)"),
        ("ig_following_button.png", "FOLLOWING BUTTON (grey 'Following' on a profile you follow)"),
        ("ig_message_button.png", "MESSAGE BUTTON (on someone's profile page)"),
        ("ig_message_input.png", "MESSAGE INPUT (text field in a chat/DM)"),
    ]
    
    for filename, description in templates_to_capture:
        filepath = TEMPLATES_DIR / filename
        
        print(f"\n{'='*60}")
        print(f"CAPTURING: {description}")
        print(f"Filename: {filename}")
        if filepath.exists():
            print("⚠️  (Already exists - will overwrite)")
        print("=" * 60)
        
        response = input("\nReady? ENTER to capture, 's' to skip: ").strip().lower()
        
        if response == 's':
            print(f"Skipped {filename}")
            continue
        
        capture_template(filename, delay=3.0)
    
    print("\n" + "=" * 60)
    print("CAPTURE COMPLETE!")
    print("=" * 60)
    print(f"\nTemplates saved to: {TEMPLATES_DIR}")
    print("\nNow run: python instagram_visual.py")


def debug_templates():
    """
    Debug all templates to see if they can be found on screen.
    """
    print("\n" + "=" * 60)
    print("DEBUG MODE - Testing Template Matching")
    print("=" * 60)
    print("\nMake sure Instagram is visible on screen!")
    print("Starting in 3 seconds...\n")
    time.sleep(3)
    
    for name, filename in TEMPLATES.items():
        path = TEMPLATES_DIR / filename
        if path.exists():
            print(f"\nTesting: {name} ({filename})")
            match = find_on_screen(filename, confidence=0.6)
            if match:
                print(f"   ✓ FOUND at ({match.x}, {match.y})")
                print(f"   Confidence: {match.confidence:.1%}")
                # Highlight by moving mouse there
                move_to(match, duration=0.3)
                time.sleep(0.5)
            else:
                print(f"   ✗ Not found on screen")
                debug_find(filename, confidence=0.5, output_file=f"debug_{name}.png")
                print(f"   Debug image saved: templates/debug_{name}.png")
        else:
            print(f"\n{name}: ⚠️ Template not captured ({filename})")


# ==============================================================================
# CLI
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(
        description=f"Instagram Visual Automation - Follow & Message @{TARGET_USERNAME}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python instagram_visual.py --capture    # Capture UI templates first
  python instagram_visual.py --debug      # Test if templates work
  python instagram_visual.py              # Run the automation
        """
    )
    
    parser.add_argument("--capture", "-c", action="store_true",
                        help="Capture templates for Instagram UI elements")
    parser.add_argument("--debug", "-d", action="store_true",
                        help="Debug mode - test if templates can be found")
    parser.add_argument("--template", "-t", type=str,
                        help="Capture a single template with this name")
    parser.add_argument("--user", "-u", type=str, default=None,
                        help=f"Target username (default: {TARGET_USERNAME})")
    parser.add_argument("--message", "-m", type=str, default=None,
                        help=f"Message to send (default: {MESSAGE_TEXT})")
    
    args = parser.parse_args()
    
    # Update globals if provided via command line
    if args.user:
        globals()['TARGET_USERNAME'] = args.user
    if args.message:
        globals()['MESSAGE_TEXT'] = args.message
    
    if args.capture:
        capture_all_templates()
    elif args.debug:
        debug_templates()
    elif args.template:
        capture_template(args.template)
    else:
        run_full_automation()


if __name__ == "__main__":
    main()
