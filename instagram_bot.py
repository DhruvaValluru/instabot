"""
Instagram Bot - Search, Follow & Message
=========================================
Simple automation using keyboard/mouse control.
No template images needed!

Usage:
    python3 instagram_bot.py

Requirements:
    pip3 install pyautogui pyobjc-core pyobjc-framework-Quartz
"""

import pyautogui
import time
import random

# ==============================================================================
# CONFIGURATION
# ==============================================================================

TARGET_USERNAME = "meganskiendiel"
MESSAGE_TEXT = "hello"

# Timing (seconds)
DELAY_SHORT = 0.5
DELAY_MEDIUM = 1.5
DELAY_LONG = 3.0

# ==============================================================================
# HELPER FUNCTIONS
# ==============================================================================

def human_delay(min_sec=1.0, max_sec=2.0):
    """Random delay to seem more human-like."""
    time.sleep(random.uniform(min_sec, max_sec))

def type_like_human(text, interval=0.08):
    """Type text with random delays between keys."""
    for char in text:
        pyautogui.write(char, interval=0)
        time.sleep(random.uniform(0.05, 0.15))

def countdown(seconds, message="Starting"):
    """Countdown timer."""
    print(f"\n{message} in {seconds} seconds...")
    print("Switch to your browser with Instagram open!")
    for i in range(seconds, 0, -1):
        print(f"  {i}...")
        time.sleep(1)
    print("  GO!\n")

# ==============================================================================
# MAIN AUTOMATION
# ==============================================================================

def run_bot():
    print("=" * 50)
    print("INSTAGRAM BOT")
    print("=" * 50)
    print(f"Target: @{TARGET_USERNAME}")
    print(f"Message: {MESSAGE_TEXT}")
    print("=" * 50)
    
    # Give user time to switch to browser
    countdown(5, "Starting automation")
    
    # ─────────────────────────────────────────────────────────
    # STEP 1: Click on Search (use keyboard shortcut)
    # ─────────────────────────────────────────────────────────
    print("[Step 1] Opening search...")
    
    # Instagram web: Click somewhere first to ensure focus
    pyautogui.click()
    human_delay(0.3, 0.5)
    
    # Press "/" or Ctrl+K to open search (Instagram shortcut)
    pyautogui.press("/")
    human_delay(1.0, 1.5)
    
    # ─────────────────────────────────────────────────────────
    # STEP 2: Type the username
    # ─────────────────────────────────────────────────────────
    print(f"[Step 2] Typing username: {TARGET_USERNAME}")
    
    type_like_human(TARGET_USERNAME)
    
    # Wait for search results
    print("         Waiting for results...")
    human_delay(2.0, 3.0)
    
    # ─────────────────────────────────────────────────────────
    # STEP 3: Select first result
    # ─────────────────────────────────────────────────────────
    print("[Step 3] Selecting from results...")
    
    # Press down arrow to select first result
    pyautogui.press("down")
    human_delay(0.3, 0.5)
    
    # Press Enter to go to profile
    pyautogui.press("enter")
    
    # Wait for profile page to load
    print("         Loading profile...")
    human_delay(3.0, 4.0)
    
    # ─────────────────────────────────────────────────────────
    # STEP 4: Click Follow button
    # ─────────────────────────────────────────────────────────
    print("[Step 4] Looking for Follow button...")
    
    # Tab through page elements to find Follow button
    # Or we can try to click at a typical position
    # Instagram Follow button is usually in the upper right of profile
    
    # Get screen size
    screen_width, screen_height = pyautogui.size()
    
    # Follow button is typically around:
    # - About 60-70% from left
    # - About 25-35% from top
    follow_x = int(screen_width * 0.65)
    follow_y = int(screen_height * 0.28)
    
    print(f"         Clicking at ({follow_x}, {follow_y})...")
    pyautogui.click(follow_x, follow_y)
    human_delay(1.5, 2.0)
    
    # ─────────────────────────────────────────────────────────
    # STEP 5: Click Message button
    # ─────────────────────────────────────────────────────────
    print("[Step 5] Looking for Message button...")
    
    # Message button is usually next to Follow button
    message_x = int(screen_width * 0.55)
    message_y = int(screen_height * 0.28)
    
    print(f"         Clicking at ({message_x}, {message_y})...")
    pyautogui.click(message_x, message_y)
    human_delay(2.0, 3.0)
    
    # ─────────────────────────────────────────────────────────
    # STEP 6: Type and send message
    # ─────────────────────────────────────────────────────────
    print(f"[Step 6] Sending message: {MESSAGE_TEXT}")
    
    # Click on message input (usually at bottom of chat)
    input_x = int(screen_width * 0.5)
    input_y = int(screen_height * 0.9)
    
    pyautogui.click(input_x, input_y)
    human_delay(0.5, 1.0)
    
    # Type the message
    type_like_human(MESSAGE_TEXT)
    human_delay(0.3, 0.5)
    
    # Press Enter to send
    pyautogui.press("enter")
    
    print("\n" + "=" * 50)
    print("✓ DONE!")
    print("=" * 50)

# ==============================================================================
# ENTRY POINT
# ==============================================================================

if __name__ == "__main__":
    try:
        run_bot()
    except KeyboardInterrupt:
        print("\n\nAborted by user.")
    except Exception as e:
        print(f"\n\nError: {e}")

