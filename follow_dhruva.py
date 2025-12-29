"""
Instagram Follow Automation Script
===================================
This script uses Selenium to:
1. Open Instagram using an existing Chrome profile (already logged in)
2. Search for a specific user
3. Follow them if not already following

Requirements:
- pip install selenium webdriver-manager
- Close all Chrome windows before running
- Be logged into Instagram in Profile 3
"""

import time
import random
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager

# ==============================================================================
# CONFIGURATION
# ==============================================================================

# Target account to follow
TARGET_USERNAME = "dhruva_valluru123"

# Chrome profile settings (Profile 3 = your Automation profile)
CHROME_USER_DATA_DIR = "/Users/dvalluru/Library/Application Support/Google/Chrome"
CHROME_PROFILE_DIR = "Profile 3"

# ==============================================================================
# HELPER FUNCTIONS
# ==============================================================================

def random_delay(min_seconds=2, max_seconds=4):
    """
    Sleep for a random duration between min and max seconds.
    This makes the automation look more human-like.
    """
    delay = random.uniform(min_seconds, max_seconds)
    print(f"   (waiting {delay:.1f}s...)")
    time.sleep(delay)


def start_chrome_manually():
    """
    Print instructions for starting Chrome with remote debugging.
    """
    print("\n" + "!" * 60)
    print("FIRST: Start Chrome manually with this command:")
    print("!" * 60)
    print()
    print('  /Applications/Google\\ Chrome.app/Contents/MacOS/Google\\ Chrome \\')
    print('    --remote-debugging-port=9222 \\')
    print(f'    --profile-directory="{CHROME_PROFILE_DIR}"')
    print()
    print("Then run this script again.")
    print("!" * 60 + "\n")


def create_driver():
    """
    Connect to an already-running Chrome instance with remote debugging enabled.
    This avoids all profile lock issues.
    """
    print("Connecting to Chrome on port 9222...")
    
    options = Options()
    options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
    
    try:
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        driver.implicitly_wait(5)
        print("Connected to Chrome successfully!")
        return driver
    except Exception as e:
        print(f"\nERROR: Could not connect to Chrome: {e}")
        start_chrome_manually()
        return None


# ==============================================================================
# MAIN AUTOMATION STEPS
# ==============================================================================

def open_instagram(driver):
    """
    Step 1: Navigate to Instagram homepage and wait for it to load.
    """
    print("\n[Step 1] Opening Instagram...")
    driver.get("https://www.instagram.com/")
    
    # Wait for page to load by checking for a known element
    try:
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        print("   Instagram loaded successfully.")
    except TimeoutException:
        print("   WARNING: Page took too long to load.")
    
    random_delay(2, 4)


def click_search_bar(driver):
    """
    Step 2: Find and click the Search bar/icon in the sidebar.
    Instagram has a search icon in the left sidebar.
    """
    print("\n[Step 2] Clicking Search bar...")
    
    try:
        # Method 1: Click the Search link in sidebar (has svg icon and "Search" text)
        search_selectors = [
            "//a[contains(@href, '#') and .//*[name()='svg' and @aria-label='Search']]",  # Search icon link
            "//span[text()='Search']/ancestor::a",  # Link containing "Search" text
            "//a[contains(@href, '/explore/')]",  # Explore link as fallback
            "//*[@aria-label='Search']",  # Any element with Search aria-label
        ]
        
        search_elem = None
        for selector in search_selectors:
            try:
                search_elem = WebDriverWait(driver, 5).until(
                    EC.element_to_be_clickable((By.XPATH, selector))
                )
                if search_elem:
                    break
            except:
                continue
        
        if search_elem:
            search_elem.click()
            print("   Search bar opened.")
            random_delay(1, 2)
            return True
        else:
            print("   Could not find Search element.")
            return False
            
    except Exception as e:
        print(f"   Error clicking search: {e}")
        return False


def search_for_user(driver, username):
    """
    Step 3: Type the username into the search input field.
    """
    print(f"\n[Step 3] Searching for '{username}'...")
    
    try:
        # Find the search input field (appears after clicking search)
        search_input = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='Search']"))
        )
        
        # Clear any existing text and type the username
        search_input.clear()
        
        # Type slowly like a human
        for char in username:
            search_input.send_keys(char)
            time.sleep(random.uniform(0.05, 0.15))
        
        print(f"   Typed '{username}' into search.")
        random_delay(2, 3)  # Wait for search results to appear
        return True
        
    except TimeoutException:
        print("   ERROR: Search input field not found.")
        return False
    except Exception as e:
        print(f"   Error typing in search: {e}")
        return False


def click_profile_result(driver, username):
    """
    Step 4: Click on the correct profile from search results.
    """
    print(f"\n[Step 4] Clicking on '{username}' in search results...")
    
    try:
        # Wait for search results to load
        # Look for a link that contains the username
        profile_link = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((
                By.XPATH, 
                f"//a[contains(@href, '/{username}/') or contains(@href, '/{username}')]"
            ))
        )
        
        profile_link.click()
        print(f"   Clicked on {username}'s profile.")
        random_delay(3, 5)  # Wait for profile page to load
        return True
        
    except TimeoutException:
        print(f"   ERROR: Could not find '{username}' in search results.")
        return False
    except Exception as e:
        print(f"   Error clicking profile: {e}")
        return False


def check_and_follow(driver):
    """
    Step 5: Check if already following, and click Follow if not.
    """
    print("\n[Step 5] Checking follow status...")
    
    try:
        # Wait for profile page to fully load
        random_delay(2, 3)
        
        # Find all buttons on the page
        buttons = driver.find_elements(By.TAG_NAME, "button")
        
        follow_button = None
        is_following = False
        
        for btn in buttons:
            btn_text = btn.text.strip()
            
            # Check if already following
            if btn_text == "Following" or btn_text == "Requested":
                is_following = True
                print(f"   Status: Already following (button says '{btn_text}')")
                break
            
            # Found the Follow button
            if btn_text == "Follow":
                follow_button = btn
                break
        
        # If already following, we're done
        if is_following:
            print("   ✓ Already following this account. No action needed.")
            return "already_following"
        
        # If we found a Follow button, click it
        if follow_button:
            print("   Found 'Follow' button. Clicking...")
            follow_button.click()
            random_delay(2, 3)
            print("   ✓ Followed successfully!")
            return "followed"
        else:
            print("   WARNING: Could not find Follow or Following button.")
            return "button_not_found"
            
    except Exception as e:
        print(f"   Error checking/clicking follow: {e}")
        return "error"


# ==============================================================================
# MAIN FUNCTION
# ==============================================================================

def main():
    """
    Main function that orchestrates all the automation steps.
    """
    print("=" * 60)
    print("INSTAGRAM FOLLOW AUTOMATION")
    print("=" * 60)
    print(f"Target account: {TARGET_USERNAME}")
    print(f"Chrome profile: {CHROME_PROFILE_DIR}")
    print("=" * 60)
    
    driver = None
    
    try:
        # Initialize the browser
        driver = create_driver()
        
        if driver is None:
            return  # Instructions printed, user needs to start Chrome first
        
        # Step 1: Open Instagram
        open_instagram(driver)
        
        # Step 2: Click the search bar
        if not click_search_bar(driver):
            print("\nFailed to open search. Exiting.")
            return
        
        # Step 3: Type the username
        if not search_for_user(driver, TARGET_USERNAME):
            print("\nFailed to search. Exiting.")
            return
        
        # Step 4: Click the profile from results
        if not click_profile_result(driver, TARGET_USERNAME):
            print("\nFailed to find profile. Exiting.")
            return
        
        # Step 5: Check follow status and follow if needed
        result = check_and_follow(driver)
        
        # Final summary
        print("\n" + "=" * 60)
        if result == "followed":
            print("SUCCESS: You are now following " + TARGET_USERNAME)
        elif result == "already_following":
            print("INFO: You were already following " + TARGET_USERNAME)
        else:
            print("INCOMPLETE: Could not complete the follow action")
        print("=" * 60)
        
        # Keep browser open briefly so you can see the result
        print("\nClosing browser in 5 seconds...")
        time.sleep(5)
        
    except KeyboardInterrupt:
        print("\n\nScript interrupted by user.")
    except Exception as e:
        print(f"\n\nUnexpected error: {e}")
    finally:
        # Always close the browser
        if driver:
            driver.quit()
            print("Browser closed.")


# ==============================================================================
# ENTRY POINT
# ==============================================================================

if __name__ == "__main__":
    main()

