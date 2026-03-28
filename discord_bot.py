import os
import time
import threading
from collections import deque
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import requests
from urllib.parse import urlparse

class DiscordBot:
    def __init__(self):
        self.driver = None
        self.profile_dir = os.path.abspath("selenium_profile")
        self.headless = True
        self.is_running = False
        self.message_queue = deque()
        self.target_server = None
        self.target_channel = None
        self.poll_thread = None
        self.my_username = None
        self.last_seen_username = None

    def start(self, headless=True):
        self.headless = headless
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass
                
        options = Options()
        if self.headless:
            options.add_argument("--headless=new")
        
        # Disable automation info bars
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        options.add_argument(f"user-data-dir={self.profile_dir}")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-software-rasterizer")
        options.add_argument("--window-size=1280,1024")
        
        self.driver = webdriver.Chrome(options=options)
        self.is_running = True
        
        # If we are starting headlessly, let's go to discord and select the channel if configured
        if self.target_server and self.target_channel:
            success = self.navigate_to_channel(self.target_server, self.target_channel)
            if not success:
                self.stop()
                return False
            
        return True
            
    def stop(self):
        self.is_running = False
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass
            self.driver = None

    def login_interactive(self):
        # Open in non-headless mode for user to log in
        success = self.start(headless=False)
        if self.driver:
            self.driver.get("https://discord.com/login")
            print("Please log in manually. The session will be saved for headless mode afterwards.")
        else:
            print("Failed to launch Chrome for interactive login.")
        
    def open_debug_window(self):
        # Stop current headless instance and reopen visible
        self.start(headless=False)

    def navigate_to_channel(self, server_id_or_name, channel_name):
        if not self.driver:
            return False
            
        self.target_server = server_id_or_name
        self.target_channel = channel_name
        
        # Navigate to Discord App
        self.driver.get("https://discord.com/app")
        
        try:
            WebDriverWait(self.driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, '[data-list-id="guildsnav"]'))
            )
        except TimeoutException:
            print(f"Timeout waiting for Discord app to load. Current URL: {self.driver.current_url}")
            return False
        except Exception as e:
            print(f"Browser closed or error checking for Discord app: {type(e).__name__}")
            return False
            
        # 1. Find the server by ID (data-list-item-id="guildsnav___<ID>") or name (data-dnd-name="<Name>")
        server_found = False
        server_selectors = [
            f'[data-list-item-id="guildsnav___{server_id_or_name}"]',
            f'[data-dnd-name="{server_id_or_name}"]'
        ]
        
        for selector in server_selectors:
            try:
                server_element = self.driver.find_element(By.CSS_SELECTOR, selector)
                # Scroll into view if needed
                self.driver.execute_script("arguments[0].scrollIntoView();", server_element)
                server_element.click()
                server_found = True
                break
            except Exception:
                continue
                
        if not server_found:
            print(f"Could not find server with identifier: {server_id_or_name}")
            return False
            
        # Give a moment for the channel list to load
        time.sleep(2)
        
        # 2. Find the channel
        # Discord channels typically have aria-label ending with " (text channel)"
        try:
            # First try a fuzzy match text search in the channels list
            channels_list = self.driver.find_element(By.ID, "channels")
            # Look for channel links containing the text
            channel_elements = channels_list.find_elements(By.XPATH, f".//a[contains(@aria-label, '{channel_name}')]")
            if not channel_elements:
                # If fuzzy match fails, just look for text exact match
                channel_elements = channels_list.find_elements(By.XPATH, f".//div[text()='{channel_name}']/ancestor::a")
            
            if channel_elements:
                self.driver.execute_script("arguments[0].scrollIntoView();", channel_elements[0])
                time.sleep(0.5)
                channel_elements[0].click()
            else:
                print(f"Could not find channel: {channel_name}")
                return False
                
        except Exception as e:
            curr = "closed browser"
            try: curr = self.driver.current_url
            except: pass
            print(f"Channel list error. Current URL: {curr}")
            return False
            
        time.sleep(2) # Give it time to load messages
        
        # Retrieve our own username to filter outbound messages
        try:
            panels = self.driver.find_elements(By.CSS_SELECTOR, '[class*="panels_"]')
            if panels:
                name_tags = panels[0].find_elements(By.CSS_SELECTOR, '[class*="nameTag_"]')
                if name_tags:
                    # Usually text is "Username\nStatus" or just "Username"
                    self.my_username = name_tags[0].text.split('\n')[0].strip()
        except:
            pass
            
        # Reset tracking
        self.last_seen_message_id = None
        self.last_seen_username = None
        return True

    def send_message(self, image_path, text=""):
        if not self.driver or not self.target_server or not self.target_channel:
            return False, "Bot not initialized or no channel selected."
            
        try:
            # 1. Upload file
            file_input = WebDriverWait(self.driver, 5).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "input.file-input[type='file']"))
            )
            # Make sure it can be interacted with
            self.driver.execute_script("arguments[0].style.display = 'block'; arguments[0].style.opacity = '1';", file_input)
            file_input.send_keys(os.path.abspath(image_path))
            
            # Wait for upload preview UI to appear
            time.sleep(1.5)
            
            # 2. Add text if needed and hit Enter
            # Focus on the textbox
            textbox = WebDriverWait(self.driver, 5).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, '[role="textbox"]'))
            )
            
            if text:
                textbox.send_keys(text)
                time.sleep(0.5)
                
            textbox.send_keys(Keys.ENTER)
            
            # Wait a moment for sending to complete
            time.sleep(1)
            return True, "Message sent via Selenium."
            
        except Exception as e:
            curr_url = self.driver.current_url if self.driver else "Unknown"
            return False, f"Failed to send (URL: {curr_url}). Are you in a text channel? Exception: {type(e).__name__}"

    def check_new_messages(self):
        # Poll the DOM for new messages
        if not self.driver or not self.target_server or not self.target_channel:
            return
            
        try:
            # Get list of messages
            message_elements = self.driver.find_elements(By.CSS_SELECTOR, 'li[id^="chat-messages-"]')
            
            if not message_elements:
                return
                
            start_index = 0
            is_initial_load = (self.last_seen_message_id is None)
            
            if self.last_seen_message_id:
                for i, el in enumerate(message_elements):
                    if el.get_attribute('id') == self.last_seen_message_id:
                        start_index = i + 1
                        break
                        
            for el in message_elements[start_index:]:
                msg_id = el.get_attribute('id')
                self.last_seen_message_id = msg_id
                
                # Check for username header in the message
                try:
                    username_el = el.find_element(By.CSS_SELECTOR, '[class*="username_"]')
                    self.last_seen_username = username_el.text.strip()
                except Exception:
                    pass
                    
                sender = self.last_seen_username or "Unknown"
                
                # Skip if we sent this message, UNLESS it's the initial history load
                if self.my_username and self.my_username == sender and not is_initial_load:
                    continue
                
                # Check for images in the message (We must target the 'a' tag to get the original CDN link)
                # Discord places the original uncompressed file in the href of the anchor wrapping the image.
                links = el.find_elements(By.CSS_SELECTOR, 'a[href*="attachments"]')
                
                downloaded_for_msg = False
                for link in links:
                    if downloaded_for_msg:
                        break
                        
                    img_url = link.get_attribute('href')
                    if not img_url:
                        continue
                    
                    # We absolutely must hit the CDN to avoid Discord's thumbnail proxy breaking the LSB data
                    if 'cdn.discordapp.com' in img_url and '.png' in img_url.lower():
                        try:
                            resp = requests.get(img_url, stream=True)
                            if resp.status_code == 200:
                                os.makedirs("memes/received", exist_ok=True)
                                fname = os.path.basename(urlparse(img_url).path)
                                if '?' in fname:
                                    fname = fname.split('?')[0]
                                if not fname.endswith('.png'):
                                    fname += '.png'
                                    
                                local_path = os.path.join("memes/received", f"{msg_id}_{fname}")
                                with open(local_path, 'wb') as f:
                                    for chunk in resp.iter_content(1024):
                                        f.write(chunk)
                                        
                                self.message_queue.append((local_path, sender))
                                downloaded_for_msg = True
                        except Exception as e:
                            print(f"Error downloading incoming image: {e}")
                            
        except Exception as e:
            # We might transiently fail if DOM refreshes
            pass

    def start_polling(self):
        if self.poll_thread and self.poll_thread.is_alive():
            return
            
        def poll():
            while self.is_running:
                if self.target_server and self.target_channel:
                    self.check_new_messages()
                time.sleep(2) # Poll every 2 seconds
                
        self.poll_thread = threading.Thread(target=poll, daemon=True)
        self.poll_thread.start()

    def get_messages(self):
        messages = []
        while self.message_queue:
            messages.append(self.message_queue.popleft())
        return messages
