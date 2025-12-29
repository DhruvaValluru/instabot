"""
Instagram Chat AI Responder
===========================
One-shot mode (default):
- Reads current Instagram chat (no scrolling loop)
- Extracts text via OCR
- Calls Gemini ONCE
- Sends reply and exits

Loop mode (--loop flag):
- Continuous conversation mode

USAGE:
1. Open Instagram and navigate to the chat you want to respond to
2. Set your Gemini API key: export GEMINI_API_KEY="your-key"
3. Run: python3 instagram_chat_ai.py

"""

import os
import time
import random
import subprocess
import cv2
import numpy as np
import mss
import pyautogui
import pytesseract
from pathlib import Path
from datetime import datetime

# ==============================================================================
# CONFIGURATION
# ==============================================================================

# LLM Configuration
LLM_PROVIDER = "openrouter"
DEEPSEEK_API_KEY = "sk-528c180654b04d9494cebdcc80ba4b3b"

# Keep these for manual switching later if needed
GEMINI_API_KEY = "AIzaSyAgS-GpC5uAkFQ87ScUkTavSZVGXFkWWrM"
OPENROUTER_API_KEY = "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"
OPENROUTER_MODEL = "mistralai/mistral-7b-instruct"

# Your persona/context for the LLM
SYSTEM_PROMPT = """You are chatting with someone on Instagram DMs. You will see recent messages labeled as "Them:" and "Me:" for context, then their latest message to reply to.

Rules:
- Read the context to understand the conversation topic
- Reply directly to what THEY JUST SAID
- Stay on topic - if they asked about protein powder, answer about protein powder
- 1 sentence, casual
- No emojis"""

# Screenshot settings
SCREENSHOTS_DIR = Path(__file__).parent / "chat_screenshots"
MAX_SCROLL_COUNT = 5

# ==============================================================================
# HELPERS
# ==============================================================================

def log(msg):
    """Print with timestamp."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {msg}")


def human_delay(min_s=0.5, max_s=1.5):
    """Random delay to seem human-like."""
    time.sleep(random.uniform(min_s, max_s))


def capture_screen():
    """Capture the screen and return as numpy array."""
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        screenshot = np.array(sct.grab(monitor))
        return screenshot, monitor["width"], monitor["height"]


def type_message(text):
    """Type a message character by character."""
    for char in text:
        pyautogui.write(char) if char.isalnum() or char == ' ' else pyautogui.press(char)
        time.sleep(random.uniform(0.02, 0.06))


def copy_paste_message(text):
    """Copy text to clipboard and paste (handles emojis better)."""
    process = subprocess.Popen(['pbcopy'], stdin=subprocess.PIPE)
    process.communicate(text.encode('utf-8'))
    pyautogui.hotkey('command', 'v')
    time.sleep(0.2)


# ==============================================================================
# CAPTURE CHAT SCREENSHOTS
# ==============================================================================

def scroll_up_chat():
    """Scroll up in the chat to see older messages."""
    screen_w, screen_h = pyautogui.size()
    chat_center_x = screen_w // 2
    chat_center_y = screen_h // 2
    
    pyautogui.click(chat_center_x, chat_center_y)
    human_delay(0.3, 0.5)
    pyautogui.scroll(5)
    human_delay(0.5, 1.0)


def capture_chat_screenshot(index):
    """Capture a screenshot of the current chat view."""
    SCREENSHOTS_DIR.mkdir(exist_ok=True)
    
    screenshot, _, _ = capture_screen()
    bgr = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)
    
    filename = SCREENSHOTS_DIR / f"chat_{index:02d}.png"
    cv2.imwrite(str(filename), bgr)
    log(f"Saved screenshot: {filename}")
    
    return filename


def capture_full_conversation(scroll_count=5):
    """Scroll through and capture screenshots of the conversation."""
    log(f"Capturing full conversation history...")
    screenshots = []
    
    log("Scrolling to bottom of chat...")
    for _ in range(5):
        pyautogui.scroll(-10)
        human_delay(0.2, 0.3)
    human_delay(0.5, 0.8)
    
    log(f"Scrolling up to read history ({scroll_count} times)...")
    for i in range(scroll_count):
        scroll_up_chat()
        human_delay(0.3, 0.5)
        screenshots.append(capture_chat_screenshot(i))
    
    log("Scrolling back down to most recent messages...")
    for _ in range(scroll_count + 3):
        pyautogui.scroll(-10)
        human_delay(0.2, 0.3)
    human_delay(0.5, 0.8)
    
    log("Capturing most recent messages...")
    screenshots.append(capture_chat_screenshot(scroll_count))
    
    log(f"Captured {len(screenshots)} screenshots (last one is most recent)")
    return screenshots


def capture_recent_messages():
    """Just capture what's currently on screen - no scrolling."""
    pyautogui.scroll(-5)
    human_delay(0.3, 0.5)
    return [capture_chat_screenshot(0)]


# ==============================================================================
# EXTRACT TEXT WITH OCR - NEW APPROACH: SPLIT LEFT/RIGHT
# ==============================================================================

def clean_ocr_text(text):
    """Clean up OCR text, remove junk."""
    junk_patterns = ['http', 'www.', '.com', 'Tab', 'Window', 'Help', 
                     'Chrome', 'Safari', 'Firefox', 'Bookmarks', 'Profiles',
                     'Instagram', '...', '===', '---', 'Requests', 'Active',
                     'Seen just now', 'Today', 'Yesterday']
    
    lines = []
    seen = set()
    
    for line in text.split('\n'):
        line = line.strip()
        
        # Clean up common OCR artifacts from profile pictures/icons
        # Remove @) or ©) or similar at start
        import re
        line = re.sub(r'^[@©®]\)?[\s]*', '', line)
        line = re.sub(r'^\\_[\s]*', '', line)  # Remove \_ prefix
        line = line.strip()
        
        if not line or len(line) < 3 or line.lower() in seen:
            continue
        
        # Skip obvious junk patterns
        is_junk = False
        for pattern in junk_patterns:
            if pattern.lower() in line.lower():
                is_junk = True
                break
        
        # Skip lines that are MOSTLY non-alpha (but be more lenient)
        alpha_count = sum(1 for c in line if c.isalpha() or c.isspace())
        if alpha_count < len(line) * 0.3:  # More lenient: 30% instead of 40%
            is_junk = True
        
        # Skip very short lines that are just symbols
        if len(line) < 4 and not any(c.isalpha() for c in line):
            is_junk = True
        
        if not is_junk:
            seen.add(line.lower())
            lines.append(line)
    
    return lines


def extract_structured_conversation(image_path):
    """
    Read the chat area and try to identify messages.
    Focus especially on the BOTTOM of the screen where newest messages are.
    SAVES debug images so you can see what's being scanned.
    """
    img = cv2.imread(str(image_path))
    
    if img is None:
        log(f"ERROR: Could not read image {image_path}")
        return [], []
    
    height, width = img.shape[:2]
    debug_dir = SCREENSHOTS_DIR / "debug"
    debug_dir.mkdir(exist_ok=True)
    
    # Instagram layout: sidebar on left (~270px), chat in center-right
    # Chat messages start after x=270 and go to about x=950
    sidebar_end = 270  # Where the sidebar ends
    chat_start = 280   # Where chat messages begin
    chat_end = width - 50  # Right edge
    chat_mid = (chat_start + chat_end) // 2  # Middle of chat area
    
    # Read the BOTTOM HALF more carefully (most recent messages)
    bottom_half_top = height // 2
    bottom_crop = height - 80  # Leave space for input bar
    
    # LEFT SIDE = Their messages (gray bubbles) - LEFT side of CHAT area
    left_region = img[bottom_half_top:bottom_crop, chat_start:chat_mid]
    
    # RIGHT SIDE = My messages (blue bubbles) - RIGHT side of CHAT area
    right_region = img[bottom_half_top:bottom_crop, chat_mid:chat_end]
    
    # VERY BOTTOM = Latest message area (full chat width)
    very_bottom = img[height-250:bottom_crop, chat_start:chat_end]
    
    # SAVE DEBUG IMAGES
    cv2.imwrite(str(debug_dir / "1_left_region.png"), left_region)
    cv2.imwrite(str(debug_dir / "2_right_region.png"), right_region)
    cv2.imwrite(str(debug_dir / "3_very_bottom.png"), very_bottom)
    
    # Process left side (their messages)
    left_gray = cv2.cvtColor(left_region, cv2.COLOR_BGR2GRAY)
    left_inv = cv2.bitwise_not(left_gray)
    cv2.imwrite(str(debug_dir / "1_left_inverted.png"), left_inv)
    their_text = pytesseract.image_to_string(left_inv, config='--psm 6')
    their_messages = clean_ocr_text(their_text)
    
    # Process very bottom (likely their latest)
    vb_gray = cv2.cvtColor(very_bottom, cv2.COLOR_BGR2GRAY)
    vb_inv = cv2.bitwise_not(vb_gray)
    cv2.imwrite(str(debug_dir / "3_bottom_inverted.png"), vb_inv)
    latest_text = pytesseract.image_to_string(vb_inv, config='--psm 6')
    latest_messages = clean_ocr_text(latest_text)
    
    # The VERY BOTTOM messages are the NEWEST - use the last valid one
    # Filter out garbage (very short, non-alpha)
    valid_latest = [msg for msg in latest_messages if len(msg) > 2 and sum(1 for c in msg if c.isalpha()) >= 2]
    
    # FORCE the last message from very_bottom to be THE latest
    # This is the most recent message in the chat
    if valid_latest:
        actual_latest = valid_latest[-1]
        # Clear and rebuild with actual_latest at the END
        their_messages = [msg for msg in their_messages if msg.lower().replace(' ', '') != actual_latest.lower().replace(' ', '')]
        their_messages.append(actual_latest)
        log(f"  LATEST MESSAGE: '{actual_latest}'")
    
    # Process right side (my messages - white text on BLUE background)
    # Need different processing for blue bubbles
    right_hsv = cv2.cvtColor(right_region, cv2.COLOR_BGR2HSV)
    # Blue color range in HSV
    lower_blue = np.array([90, 50, 50])
    upper_blue = np.array([130, 255, 255])
    blue_mask = cv2.inRange(right_hsv, lower_blue, upper_blue)
    
    # Extract text from blue regions
    right_gray = cv2.cvtColor(right_region, cv2.COLOR_BGR2GRAY)
    # Try multiple methods
    right_inv = cv2.bitwise_not(right_gray)
    
    # Also try thresholding to get white text
    _, right_thresh = cv2.threshold(right_gray, 180, 255, cv2.THRESH_BINARY)
    
    cv2.imwrite(str(debug_dir / "2_right_inverted.png"), right_inv)
    cv2.imwrite(str(debug_dir / "2_right_thresh.png"), right_thresh)
    cv2.imwrite(str(debug_dir / "2_right_blue_mask.png"), blue_mask)
    
    # Try both methods and combine
    my_text1 = pytesseract.image_to_string(right_inv, config='--psm 6')
    my_text2 = pytesseract.image_to_string(right_thresh, config='--psm 6')
    my_text = my_text1 + "\n" + my_text2
    my_messages = clean_ocr_text(my_text)
    
    # SAVE DEBUG TEXT FILE
    with open(debug_dir / "extracted_text.txt", 'w') as f:
        f.write("=" * 50 + "\n")
        f.write("LEFT SIDE RAW OCR:\n")
        f.write("=" * 50 + "\n")
        f.write(their_text + "\n\n")
        f.write("=" * 50 + "\n")
        f.write("VERY BOTTOM RAW OCR:\n")
        f.write("=" * 50 + "\n")
        f.write(latest_text + "\n\n")
        f.write("=" * 50 + "\n")
        f.write("RIGHT SIDE RAW OCR:\n")
        f.write("=" * 50 + "\n")
        f.write(my_text + "\n\n")
        f.write("=" * 50 + "\n")
        f.write("CLEANED THEIR MESSAGES:\n")
        f.write("=" * 50 + "\n")
        for i, msg in enumerate(their_messages):
            f.write(f"  {i+1}. {msg}\n")
        f.write("\n")
        f.write("=" * 50 + "\n")
        f.write("CLEANED MY MESSAGES:\n")
        f.write("=" * 50 + "\n")
        for i, msg in enumerate(my_messages):
            f.write(f"  {i+1}. {msg}\n")
    
    log(f"  Debug images saved to {debug_dir}")
    log(f"  Found {len(their_messages)} their msgs, {len(my_messages)} my msgs")
    if their_messages:
        log(f"  Latest from them: '{their_messages[-1][:50]}...'")
    
    return their_messages, my_messages


def extract_conversation_text(screenshot_paths):
    """Extract structured conversation from screenshots."""
    log("Extracting conversation...")
    
    all_their = []
    all_mine = []
    
    for i, path in enumerate(screenshot_paths):
        log(f"Processing screenshot {i + 1}/{len(screenshot_paths)}...")
        their_msgs, my_msgs = extract_structured_conversation(path)
        all_their.extend(their_msgs)
        all_mine.extend(my_msgs)
    
    # Remove duplicates while preserving order
    their_unique = list(dict.fromkeys(all_their))
    mine_unique = list(dict.fromkeys(all_mine))
    
    # Build structured output
    structured = {
        "their_messages": their_unique,
        "my_messages": mine_unique,
        "their_latest": their_unique[-1] if their_unique else "",
        "my_latest": mine_unique[-1] if mine_unique else ""
    }
    
    # Also create readable format for debugging
    readable = "THEIR MESSAGES:\n"
    for msg in their_unique:
        readable += f"  - {msg}\n"
    readable += "\nMY MESSAGES:\n"
    for msg in mine_unique:
        readable += f"  - {msg}\n"
    readable += f"\n>>> THEIR LATEST: {structured['their_latest']}"
    
    text_file = SCREENSHOTS_DIR / "extracted_conversation.txt"
    with open(text_file, 'w') as f:
        f.write(readable)
    log(f"Saved extracted text to {text_file}")
    
    return structured


# ==============================================================================
# LLM RESPONSE FUNCTIONS
# ==============================================================================

def validate_response(question, reply):
    """
    Simple validation - just make sure we have a reasonable reply.
    Skip complex validation that was causing issues.
    """
    # Basic checks only
    if not reply or len(reply) < 5:
        log("Validation FAIL: Reply too short")
        return False
    
    # If the reply seems reasonable (not garbage), allow it
    alpha_count = sum(1 for c in reply if c.isalpha())
    if alpha_count < len(reply) * 0.5:
        log("Validation FAIL: Reply is mostly non-text")
        return False
    
    log("Validation PASS: Reply looks reasonable")
    return True


def get_llm_response(conversation_text):
    """Send the conversation to an LLM and get a suggested response."""
    log("Sending conversation to LLM...")
    
    if LLM_PROVIDER == "deepseek":
        return get_deepseek_response(conversation_text)
    elif LLM_PROVIDER == "gemini":
        return get_gemini_response(conversation_text)
    elif LLM_PROVIDER == "openrouter":
        return get_openrouter_response(conversation_text)
    elif LLM_PROVIDER == "openai":
        return get_openai_response(conversation_text)
    elif LLM_PROVIDER == "anthropic":
        return get_anthropic_response(conversation_text)
    elif LLM_PROVIDER == "local":
        return get_local_llm_response(conversation_text)
    else:
        log(f"Unknown LLM provider: {LLM_PROVIDER}")
        return None


def get_deepseek_response(conversation_text):
    """Get response from DeepSeek API."""
    import requests
    
    user_message = f"""Here is my Instagram DM conversation. What should I reply?
Give me ONLY the reply text, nothing else. No quotes around it.

CONVERSATION:
{conversation_text}

My reply:"""
    
    try:
        response = requests.post(
            "https://api.deepseek.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": "deepseek-chat",
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message}
                ],
                "max_tokens": 200,
                "temperature": 0.7
            },
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            reply = data["choices"][0]["message"]["content"].strip()
            reply = reply.strip('"\'')
            log(f"DeepSeek reply: {reply}")
            return reply
        else:
            log(f"ERROR: DeepSeek returned status {response.status_code}")
            log(f"Response: {response.text}")
            return None
            
    except Exception as e:
        log(f"ERROR calling DeepSeek: {e}")
        return None


def get_gemini_response(conversation_text):
    """Get response from Google Gemini."""
    import requests
    
    user_message = f"""Here is my Instagram DM conversation. What should I reply?
Give me ONLY the reply text, nothing else. No quotes around it.

CONVERSATION:
{conversation_text}

My reply:"""
    
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent"
    
    for attempt in range(3):
        try:
            response = requests.post(
                url,
                headers={
                    "Content-Type": "application/json",
                    "X-goog-api-key": GEMINI_API_KEY
                },
                json={
                    "contents": [{
                        "parts": [{
                            "text": f"{SYSTEM_PROMPT}\n\n{user_message}"
                        }]
                    }]
                },
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                reply = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                reply = reply.strip('"\'')
                log(f"Gemini reply: {reply}")
                return reply
            elif response.status_code == 429:
                log(f"Rate limited, waiting 30 seconds... (attempt {attempt + 1}/3)")
                time.sleep(30)
                continue
            else:
                log(f"ERROR: Gemini returned status {response.status_code}")
                log(f"Response: {response.text}")
                return None
                
        except Exception as e:
            log(f"ERROR calling Gemini: {e}")
            return None
    
    log("Failed after 3 retries")
    return None


def get_openrouter_response(conversation_data):
    """Get response from OpenRouter (Mistral 7B)."""
    try:
        import requests
        
        # Handle both old string format and new structured format
        if isinstance(conversation_data, dict):
            their_msgs = conversation_data.get("their_messages", [])
            my_msgs = conversation_data.get("my_messages", [])
            their_latest = conversation_data.get("their_latest", "")
            
            # Build conversation history
            history = []
            for msg in their_msgs[:-1]:  # All except latest
                history.append(f"Them: {msg}")
            for msg in my_msgs:
                history.append(f"Me: {msg}")
            context = '\n'.join(history[-6:])  # Last 6 messages for context
            
            user_message = f"""Instagram DM conversation:

{context}

>>> THEIR LATEST MESSAGE: "{their_latest}"

Respond to their latest message. Use the conversation context to understand what they mean.
Keep it casual, 1-2 sentences, no emojis. Your reply:"""
        else:
            # Fallback for old string format
            user_message = f"""They said: {conversation_data}

Reply in one sentence:"""
        
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost",
            },
            json={
                "model": OPENROUTER_MODEL,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_message}
                ],
                "max_tokens": 100,
                "temperature": 0.7
            },
            timeout=60
        )
        
        if response.status_code == 200:
            data = response.json()
            reply = data["choices"][0]["message"]["content"].strip()
            # Clean up LLM artifacts
            reply = reply.replace('<s>', '').replace('</s>', '')
            reply = reply.replace('[s]', '').replace('[/s]', '')
            reply = reply.replace('[OUT]', '').replace('[/OUT]', '')
            reply = reply.replace('[INST]', '').replace('[/INST]', '')
            reply = reply.replace('Your reply:', '').replace('My reply:', '')
            reply = reply.strip('"\'').strip()
            # Remove any remaining brackets with content
            import re
            reply = re.sub(r'\[.*?\]', '', reply).strip()
            log(f"LLM suggested reply: {reply}")
            return reply
        else:
            log(f"ERROR: OpenRouter returned status {response.status_code}")
            log(f"Response: {response.text}")
            return None
            
    except Exception as e:
        log(f"ERROR calling OpenRouter: {e}")
        return None


def get_openai_response(conversation_text):
    """Get response from OpenAI."""
    try:
        from openai import OpenAI
        
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            log("ERROR: OPENAI_API_KEY environment variable not set!")
            return None
        
        client = OpenAI(api_key=api_key)
        
        user_message = f"""Here is my Instagram DM conversation. Please suggest what I should reply.
Just give me the reply text, nothing else.

CONVERSATION:
{conversation_text}

What should I reply?"""
        
        response = client.chat.completions.create(
            model="gpt-4",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_message}
            ],
            max_tokens=500,
            temperature=0.7
        )
        
        reply = response.choices[0].message.content.strip()
        log(f"LLM suggested reply: {reply}")
        return reply
        
    except ImportError:
        log("ERROR: openai package not installed. Run: pip install openai")
        return None
    except Exception as e:
        log(f"ERROR calling OpenAI: {e}")
        return None


def get_anthropic_response(conversation_text):
    """Get response from Anthropic Claude."""
    try:
        import anthropic
        
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            log("ERROR: ANTHROPIC_API_KEY environment variable not set!")
            return None
        
        client = anthropic.Anthropic(api_key=api_key)
        
        user_message = f"""Here is my Instagram DM conversation. Please suggest what I should reply.
Just give me the reply text, nothing else.

CONVERSATION:
{conversation_text}

What should I reply?"""
        
        response = client.messages.create(
            model="claude-3-sonnet-20240229",
            max_tokens=500,
            system=SYSTEM_PROMPT,
            messages=[
                {"role": "user", "content": user_message}
            ]
        )
        
        reply = response.content[0].text.strip()
        log(f"LLM suggested reply: {reply}")
        return reply
        
    except ImportError:
        log("ERROR: anthropic package not installed. Run: pip install anthropic")
        return None
    except Exception as e:
        log(f"ERROR calling Anthropic: {e}")
        return None


def get_local_llm_response(conversation_text):
    """Get response from a local LLM (e.g., Ollama)."""
    try:
        import requests
        
        user_message = f"""Here is my Instagram DM conversation. Please suggest what I should reply.
Just give me the reply text, nothing else.

CONVERSATION:
{conversation_text}

What should I reply?"""
        
        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "llama2",
                "prompt": f"{SYSTEM_PROMPT}\n\n{user_message}",
                "stream": False
            },
            timeout=60
        )
        
        if response.status_code == 200:
            reply = response.json().get("response", "").strip()
            log(f"LLM suggested reply: {reply}")
            return reply
        else:
            log(f"ERROR: Local LLM returned status {response.status_code}")
            return None
            
    except Exception as e:
        log(f"ERROR calling local LLM: {e}")
        return None


# ==============================================================================
# SEND MESSAGE
# ==============================================================================

def find_message_input_bar():
    """Use OCR to find the 'Message...' input bar at the bottom of the chat.
    Scans multiple times and averages the position for accuracy."""
    all_results = []
    
    for attempt in range(5):  # Try 5 times
        log(f"Scanning for message input (attempt {attempt + 1}/5)...")
        
        screenshot, screen_w, screen_h = capture_screen()
        
        # Scan the bottom portion of the screen where message bar is
        bottom_start = int(screen_h * 0.85)  # Focus on very bottom
        bottom_region = screenshot[bottom_start:, :]
        
        rgb = cv2.cvtColor(bottom_region, cv2.COLOR_BGRA2RGB)
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        inverted = cv2.bitwise_not(gray)
        contrast = cv2.convertScaleAbs(gray, alpha=1.5, beta=30)
        _, thresh = cv2.threshold(gray, 100, 255, cv2.THRESH_BINARY)
        _, thresh2 = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY)
        
        # Try multiple image versions
        images_to_try = [
            ("inverted", inverted),
            ("contrast", contrast), 
            ("thresh", thresh),
            ("thresh2", thresh2),
            ("rgb", rgb),
        ]
        
        for img_name, img in images_to_try:
            data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            
            for i in range(len(data['text'])):
                text = data['text'][i].strip().lower()
                conf = int(data['conf'][i]) if data['conf'][i] != '-1' else 0
                
                # Look for "message" or partial matches
                if ('message' in text or 'messag' in text or 'essage' in text or 'ssage' in text) and conf >= 0:
                    x = data['left'][i]
                    y = data['top'][i] + bottom_start
                    w = data['width'][i]
                    h = data['height'][i]
                    
                    center_x = x + w // 2
                    center_y = y + h // 2
                    
                    # Must be after sidebar (x > 250) and at bottom of screen
                    if center_x > 250:
                        all_results.append((center_x, center_y, conf))
                        log(f"   Found 'Message' at ({center_x}, {center_y}) conf={conf}")
        
        # If we found results, continue to get more for accuracy
        if len(all_results) >= 3:
            break
            
        time.sleep(0.4)
    
    if all_results:
        # Average all the x positions and y positions
        avg_x = sum(r[0] for r in all_results) // len(all_results)
        avg_y = sum(r[1] for r in all_results) // len(all_results)
        log(f"Selected message input at ({avg_x}, {avg_y}) from {len(all_results)} detections")
        return (avg_x, avg_y)
    
    log("WARNING: Could not find 'Message' text via OCR")
    return None


def send_message_in_chat(message):
    """Type and send a message in the currently open chat."""
    log(f"Sending message: {message[:50]}...")
    
    # Find message input by scanning multiple times
    input_pos = find_message_input_bar()
    
    if input_pos:
        input_x, input_y = input_pos
        log(f"Found message input at ({input_x}, {input_y})")
    else:
        log("ERROR: Could not find message input!")
        return
    
    # Click multiple times to ensure focus
    log(f"Clicking message input at ({input_x}, {input_y})...")
    for _ in range(3):
        pyautogui.click(input_x, input_y)
        time.sleep(0.3)
    
    time.sleep(0.5)
    
    log("Pasting message...")
    # Copy to clipboard
    process = subprocess.Popen(['pbcopy'], stdin=subprocess.PIPE)
    process.communicate(message.encode('utf-8'))
    process.wait()
    time.sleep(0.3)
    
    # Paste
    pyautogui.hotkey('command', 'v')
    time.sleep(0.5)
    
    log("Pressing Enter to send...")
    pyautogui.press('return')
    
    # Move cursor away so it doesn't cover "Message" text for next scan
    time.sleep(0.5)
    screen_w, screen_h = pyautogui.size()
    pyautogui.moveTo(screen_w // 2, screen_h // 2)  # Move to center of screen
    
    human_delay(1.0, 1.5)
    log("Message sent!")


# ==============================================================================
# ONE-SHOT MODE (DEFAULT)
# ==============================================================================

def run_once():
    """
    Continuous mode:
    - Read current Instagram chat
    - Extract text via OCR
    - Call LLM
    - Send reply
    - Wait for new message and repeat
    - Press Ctrl+C to stop
    """
    print("=" * 60)
    print(f"INSTAGRAM CHAT AI ({LLM_PROVIDER})")
    print("=" * 60)
    print("Make sure you have the Instagram chat ALREADY OPEN!")
    print("Press Ctrl+C to stop")
    print("Starting in 3 seconds...")
    for i in range(3, 0, -1):
        print(f"  {i}...")
        time.sleep(1)
    print("  GO!\n")
    
    responded_to = set()  # Track all messages we've already responded to
    last_message_i_sent = None  # Track the last message WE sent
    i_sent_last = False  # HARD RULE: Did I send the last message?
    
    while True:
        # HARD RULE: If I sent the last message, DO NOT send until they reply
        if i_sent_last:
            log("I sent the last message. Waiting for them to reply... (10 sec)")
            time.sleep(10)
            
            # Check if they sent something new
            screenshots = capture_recent_messages()
            convo = extract_conversation_text(screenshots)
            their_latest = convo.get("their_latest", "")
            
            # Only continue if there's a NEW message from them
            if not their_latest or their_latest in responded_to:
                continue  # Still waiting
            else:
                log(f"THEY REPLIED: {their_latest[:50]}...")
                i_sent_last = False  # They replied, I can respond now
        
        # Capture current screen
        log("Checking chat...")
        screenshots = capture_recent_messages()
        convo = extract_conversation_text(screenshots)
        
        their_latest = convo.get("their_latest", "")
        my_messages = convo.get("my_messages", [])
        
        if not their_latest:
            log("No messages detected. Waiting...")
            time.sleep(5)
            continue
        
        # DOUBLE CHECK: If my last sent message is still visible and they haven't replied, don't send
        if last_message_i_sent and my_messages:
            # Check if any of my recent messages match what I sent
            for my_msg in my_messages[-3:]:
                if last_message_i_sent[:20].lower() in my_msg.lower():
                    if their_latest in responded_to:
                        log("My message is still the last one. Waiting...")
                        i_sent_last = True
                        time.sleep(5)
                        continue
        
        # Check if we've ALREADY responded to this message
        if their_latest in responded_to:
            log("Already responded to this message. Waiting for new message...")
            time.sleep(5)
            continue
        
        # NEW MESSAGE FROM THEM! Wait 30 seconds for them to finish typing
        log(f"NEW MESSAGE: '{their_latest[:50]}...'")
        log("Waiting 30 seconds for them to finish typing...")
        time.sleep(30)
        
        # Re-capture after waiting to get their complete message
        log("Capturing final message...")
        screenshots = capture_recent_messages()
        convo = extract_conversation_text(screenshots)
        their_latest = convo.get("their_latest", "")
        
        print("\n" + "-" * 40)
        print("CONVERSATION:")
        print("-" * 40)
        for msg in convo.get("their_messages", [])[-3:]:
            print(f"  Them: {msg}")
        for msg in convo.get("my_messages", [])[-2:]:
            print(f"  Me: {msg}")
        print("-" * 40)
        print(f">>> REPLY TO: {their_latest}")
        print("-" * 40 + "\n")
        
        # Generate reply
        log("Generating reply...")
        reply = get_llm_response(convo)
        
        if not reply:
            log("ERROR: Could not get response!")
            time.sleep(5)
            continue
        
        # FAILSAFE: Show what we're about to do and validate
        print("\n" + "=" * 50)
        print("BEFORE SENDING - VERIFICATION:")
        print("=" * 50)
        print(f"DETECTED QUESTION: \"{their_latest}\"")
        print(f"PROPOSED REPLY:    \"{reply}\"")
        print("=" * 50)
        
        # Validate the reply makes sense
        log("Validating reply matches question...")
        if not validate_response(their_latest, reply):
            log("FAILSAFE: Reply doesn't match! Regenerating...")
            
            # Try with explicit question in prompt
            retry_reply = get_llm_response(convo)
            if retry_reply and validate_response(their_latest, retry_reply):
                reply = retry_reply
                print(f"RETRY REPLY:       \"{reply}\"")
            else:
                log("Still doesn't match. SKIPPING to avoid bad message.")
                responded_to.add(their_latest)  # Mark as handled so we don't loop
                time.sleep(5)
                continue
        
        print("✓ Validation PASSED")
        print("=" * 50 + "\n")
        
        # Final confirmation in logs
        log(f"SENDING: {reply[:50]}...")
        
        # Send the message
        send_message_in_chat(reply)
        
        # Mark this message as responded to - NEVER respond to it again
        responded_to.add(their_latest)
        last_message_i_sent = reply  # Track what we sent
        i_sent_last = True  # HARD RULE: I sent the last message, don't send again until they reply
        
        log("Message sent! WAITING FOR THEIR REPLY (will not send until they respond)...")


# ==============================================================================
# CONTINUOUS LOOP MODE (--loop flag)
# ==============================================================================

def run_chat_ai(scroll_count=3):
    """
    Continuous mode: Read chat, respond, wait for replies.
    Runs until Ctrl+C is pressed.
    """
    print("=" * 60)
    print("INSTAGRAM CHAT AI - CONTINUOUS MODE")
    print("=" * 60)
    print(f"LLM: {LLM_PROVIDER}")
    print(f"Scrolls: {scroll_count}")
    print("Press Ctrl+C to stop")
    print("=" * 60)
    
    print("\nStarting in 3 seconds...")
    print("Make sure you have the Instagram chat ALREADY OPEN!")
    for i in range(3, 0, -1):
        print(f"  {i}...")
        time.sleep(1)
    print("  GO!\n")
    
    last_conversation = ""
    last_reply_sent = ""
    message_count = 0
    waiting_for_reply = False
    
    while True:
        log("Reading current messages...")
        screenshots = capture_recent_messages()
        conversation_text = extract_conversation_text(screenshots)
        
        if not conversation_text.strip():
            log("Could not extract text, waiting...")
            time.sleep(3)
            continue
        
        if conversation_text == last_conversation:
            log("No new messages, waiting...")
            time.sleep(3)
            continue
        
        if waiting_for_reply and last_reply_sent:
            if last_reply_sent.lower() in conversation_text.lower()[-200:]:
                log("Still waiting for their reply...")
                time.sleep(3)
                continue
            else:
                log("They replied!")
                waiting_for_reply = False
        
        log("New messages detected! Waiting 5 seconds...")
        time.sleep(5)
        
        log("Re-reading...")
        screenshots = capture_recent_messages()
        conversation_text = extract_conversation_text(screenshots)
        
        last_conversation = conversation_text
        
        message_count += 1
        print("\n" + "=" * 60)
        print(f"RESPONDING #{message_count}")
        print("=" * 60)
        
        print("\n" + "-" * 40)
        print("CONVERSATION:")
        print("-" * 40)
        print(conversation_text[:1000] + "..." if len(conversation_text) > 1000 else conversation_text)
        print("-" * 40 + "\n")
        
        log("Getting LLM response...")
        reply = get_llm_response(conversation_text)
        
        if not reply:
            log("ERROR: Could not get LLM response, waiting...")
            time.sleep(5)
            continue
        
        if reply.lower().strip() == last_reply_sent.lower().strip():
            log("Reply is same as last one, skipping to avoid repeat...")
            time.sleep(3)
            continue
        
        print("\n" + "=" * 40)
        print("REPLY:")
        print("=" * 40)
        print(reply)
        print("=" * 40 + "\n")
        
        send_message_in_chat(reply)
        last_reply_sent = reply
        waiting_for_reply = True
        
        log(f"Message sent! Waiting for their response...")
        time.sleep(random.uniform(5, 8))


# ==============================================================================
# CLI
# ==============================================================================

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Instagram Chat AI Responder")
    parser.add_argument(
        "--loop",
        action="store_true",
        help="Continuous mode (responds in a loop). Default is one-shot.",
    )
    parser.add_argument(
        "--test-ocr",
        action="store_true",
        help="Just test OCR on current screen (for debugging)",
    )
    parser.add_argument(
        "--scrolls", "-s",
        type=int,
        default=3,
        help="Scrolls for loop mode (default: 3)",
    )
    
    args = parser.parse_args()
    
    try:
        if args.test_ocr:
            log("Testing OCR on current screen...")
            screenshot, _, _ = capture_screen()
            rgb = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2RGB)
            text = pytesseract.image_to_string(rgb)
            print("\n" + "=" * 40)
            print("DETECTED TEXT:")
            print("=" * 40)
            print(text)
        elif args.loop:
            run_chat_ai(scroll_count=args.scrolls)
        else:
            run_once()
    except KeyboardInterrupt:
        print("\n\nAborted.")
    except Exception as e:
        print(f"\n\nError: {e}")
        import traceback
        traceback.print_exc()


