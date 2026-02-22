import time
import logging
import sys
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoAlertPresentException
from enum import Enum

# UTF-8 encoding setup
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(
            f'sms_automation_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log',
            encoding='utf-8'
        ),
        logging.StreamHandler(sys.stdout)
    ]
)

class ProcessState(Enum):
    IDLE = "idle"
    CLICKING_PROCESS = "clicking_process"
    WAITING_FOR_ALERT = "waiting_for_alert"
    HANDLING_ALERT = "handling_alert"
    COOLING_DOWN = "cooling_down"
    COMPLETED = "completed"
    ERROR = "error"

class SMSFileProcessor:
    DEFAULT_USERNAME = "WebUser1"
    DEFAULT_PASSWORD = "Pass@321"
    
    def __init__(self, base_url, username=None, password=None, cluster_name="Unknown"):
        self.base_url = base_url
        self.username = username or self.DEFAULT_USERNAME
        self.password = password or self.DEFAULT_PASSWORD
        self.cluster_name = cluster_name
        self.driver = None
        self.current_state = ProcessState.IDLE
        self.processed_files = []
        self.failed_files = []
        
        logging.info(f"[CONFIG] Cluster: {self.cluster_name}")
        logging.info(f"[CONFIG] Username: {self.username}")
        logging.info(f"[CONFIG] Password: {'*' * len(self.password)}")
        
    def initialize_browser(self):
        """Initialize browser with optimal settings"""
        try:
            options = webdriver.ChromeOptions()
            options.add_argument('--start-maximized')
            options.add_argument('--disable-notifications')
            options.add_argument('--disable-blink-features=AutomationControlled')
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option('useAutomationExtension', False)
            
            self.driver = webdriver.Chrome(options=options)
            self.driver.implicitly_wait(10)
            logging.info(f"[SUCCESS] Browser initialized for {self.cluster_name}")
            return True
        except Exception as e:
            logging.error(f"[ERROR] Browser initialization failed: {e}")
            return False
    
    def login(self):
        """Enhanced auto-login with multiple strategies"""
        try:
            self.driver.get(self.base_url)
            time.sleep(4)
            
            logging.info(f"[LOGIN] Attempting login for {self.cluster_name}")
            
            # Check if already logged in
            if self._is_logged_in():
                logging.info(f"[SUCCESS] Already logged in")
                return True
            
            # STRATEGY 1: Find username field
            username_field = None
            username_strategies = [
                (By.XPATH, "//form//div[1]//input[@type='text']"),
                (By.XPATH, "//form//div[1]//input[not(@type='password')]"),
                (By.XPATH, "//label[contains(text(), 'Username')]/following-sibling::br/following-sibling::input"),
                (By.XPATH, "//label[contains(text(), 'Username')]/../input"),
                (By.XPATH, "//input[@placeholder='Username']"),
                (By.NAME, "username"),
                (By.ID, "username"),
                (By.XPATH, "//input[@type='text' and not(@type='password')][1]"),
                (By.CSS_SELECTOR, "form input[type='text']:not([type='password'])"),
            ]
            
            for by, value in username_strategies:
                try:
                    element = WebDriverWait(self.driver, 2).until(
                        EC.presence_of_element_located((by, value))
                    )
                    if element.is_displayed() and element.is_enabled():
                        username_field = element
                        logging.info(f"[FOUND] ✓ Username field: {by}={value}")
                        break
                except:
                    continue
            
            # STRATEGY 2: Find password field
            password_field = None
            password_strategies = [
                (By.XPATH, "//form//div[2]//input[@type='password']"),
                (By.XPATH, "//input[@type='password']"),
                (By.XPATH, "//label[contains(text(), 'Password')]/following-sibling::br/following-sibling::input[@type='password']"),
                (By.XPATH, "//label[contains(text(), 'Password')]/../input[@type='password']"),
                (By.NAME, "password"),
                (By.ID, "password"),
                (By.CSS_SELECTOR, "input[type='password']"),
            ]
            
            for by, value in password_strategies:
                try:
                    element = WebDriverWait(self.driver, 2).until(
                        EC.presence_of_element_located((by, value))
                    )
                    if element.is_displayed() and element.is_enabled():
                        password_field = element
                        logging.info(f"[FOUND] ✓ Password field: {by}={value}")
                        break
                except:
                    continue
            
            if not username_field or not password_field:
                logging.warning("[WARNING] Login fields not found, assuming no login required")
                return True
            
            # STRATEGY 3: Fill credentials with MULTIPLE methods
            logging.info(f"[AUTOFILL] Starting credential fill...")
            
            # Method 1: JavaScript Direct Value Assignment
            try:
                self.driver.execute_script(
                    f"arguments[0].value = '{self.username}';",
                    username_field
                )
                self.driver.execute_script(
                    "arguments[0].dispatchEvent(new Event('input', { bubbles: true }));"
                    "arguments[0].dispatchEvent(new Event('change', { bubbles: true }));",
                    username_field
                )
                logging.info(f"[AUTOFILL] ✓ Username set (JS): {self.username}")
            except Exception as e:
                logging.warning(f"[WARNING] JS username fill failed: {e}")
            
            time.sleep(0.5)
            
            try:
                self.driver.execute_script(
                    f"arguments[0].value = '{self.password}';",
                    password_field
                )
                self.driver.execute_script(
                    "arguments[0].dispatchEvent(new Event('input', { bubbles: true }));"
                    "arguments[0].dispatchEvent(new Event('change', { bubbles: true }));",
                    password_field
                )
                logging.info(f"[AUTOFILL] ✓ Password set (JS): {'*' * len(self.password)}")
            except Exception as e:
                logging.warning(f"[WARNING] JS password fill failed: {e}")
            
            time.sleep(0.5)
            
            # Method 2: Click + Clear + SendKeys (Backup)
            try:
                username_field.click()
                time.sleep(0.3)
                username_field.clear()
                username_field.send_keys(self.username)
                logging.info("[AUTOFILL] ✓ Username typed (Selenium)")
            except Exception as e:
                logging.warning(f"[WARNING] Selenium username fill failed: {e}")
            
            try:
                password_field.click()
                time.sleep(0.3)
                password_field.clear()
                password_field.send_keys(self.password)
                logging.info("[AUTOFILL] ✓ Password typed (Selenium)")
            except Exception as e:
                logging.warning(f"[WARNING] Selenium password fill failed: {e}")
            
            time.sleep(1)
            
            # VERIFICATION: Check if fields are filled
            try:
                username_value = self.driver.execute_script("return arguments[0].value;", username_field)
                password_value = self.driver.execute_script("return arguments[0].value;", password_field)
                
                logging.info(f"[VERIFY] Username field value: '{username_value}'")
                logging.info(f"[VERIFY] Password field length: {len(password_value)} chars")
                
                if not username_value or len(password_value) == 0:
                    logging.warning("[WARNING] Fields appear empty, trying force fill...")
                    
                    # FORCE FILL using setAttribute
                    self.driver.execute_script(
                        f"arguments[0].setAttribute('value', '{self.username}');",
                        username_field
                    )
                    self.driver.execute_script(
                        f"arguments[0].setAttribute('value', '{self.password}');",
                        password_field
                    )
                    time.sleep(0.5)
            except Exception as e:
                logging.warning(f"[WARNING] Verification failed: {e}")
            
            # Highlight filled fields (visual confirmation)
            try:
                self.driver.execute_script(
                    "arguments[0].style.border='3px solid green'; arguments[0].style.backgroundColor='#e8f5e9';",
                    username_field
                )
                self.driver.execute_script(
                    "arguments[0].style.border='3px solid green'; arguments[0].style.backgroundColor='#e8f5e9';",
                    password_field
                )
            except:
                pass
            
            time.sleep(1)
            
            # STRATEGY 4: Find and click login button
            login_button = None
            button_strategies = [
                (By.XPATH, "//button[contains(@class, 'btn') and contains(@class, 'primary') and @type='submit']"),
                (By.XPATH, "//button[@type='submit' and contains(@class, 'primary')]"),
                (By.XPATH, "//button[contains(text(), 'Sign in') and @type='submit']"),
                (By.XPATH, "//button[@type='submit']"),
                (By.CSS_SELECTOR, "button.btn.primary[type='submit']"),
                (By.CSS_SELECTOR, "button[type='submit']"),
                (By.XPATH, "//button[contains(text(), 'Login')]"),
                (By.XPATH, "//input[@type='submit']"),
            ]
            
            for by, value in button_strategies:
                try:
                    element = WebDriverWait(self.driver, 2).until(
                        EC.element_to_be_clickable((by, value))
                    )
                    if element.is_displayed() and element.is_enabled():
                        login_button = element
                        logging.info(f"[FOUND] ✓ Login button: {by}={value}")
                        break
                except:
                    continue
            
            # Click login button with multiple methods
            if login_button:
                try:
                    # Highlight button
                    self.driver.execute_script(
                        "arguments[0].style.border='5px solid lime'; arguments[0].style.boxShadow='0 0 20px lime';",
                        login_button
                    )
                    time.sleep(0.5)
                    
                    # Method 1: JavaScript click
                    self.driver.execute_script("arguments[0].click();", login_button)
                    logging.info("[LOGIN] ✓ Button clicked (JavaScript)")
                except Exception as e1:
                    logging.warning(f"[WARNING] JS click failed: {e1}")
                    try:
                        # Method 2: Regular click
                        login_button.click()
                        logging.info("[LOGIN] ✓ Button clicked (Selenium)")
                    except Exception as e2:
                        logging.warning(f"[WARNING] Selenium click failed: {e2}")
                        # Method 3: Submit form
                        try:
                            form = self.driver.find_element(By.TAG_NAME, "form")
                            self.driver.execute_script("arguments[0].submit();", form)
                            logging.info("[LOGIN] ✓ Form submitted")
                        except Exception as e3:
                            logging.error(f"[ERROR] All click methods failed: {e3}")
            else:
                # Fallback: Press Enter on password field
                logging.info("[LOGIN] No button found, pressing Enter on password field")
                password_field.send_keys(Keys.RETURN)
            
            time.sleep(4)
            
            # Verify login success
            if self._is_logged_in():
                logging.info(f"[SUCCESS] ✅ Login successful for {self.cluster_name}")
                return True
            else:
                logging.warning("[WARNING] Login status unclear, continuing anyway...")
                return True
                
        except Exception as e:
            logging.error(f"[ERROR] Login failed: {e}")
            import traceback
            logging.error(traceback.format_exc())
            return False
    
    def _is_logged_in(self):
        """Check if user is already logged in"""
        indicators = [
            (By.XPATH, "//button[contains(text(), 'Logout')]"),
            (By.XPATH, "//a[contains(text(), 'Logout')]"),
            (By.XPATH, "//button[contains(text(), 'Sign out')]"),
            (By.XPATH, "//table//tbody//tr"),
            (By.XPATH, "//button[text()='Process']"),
            (By.XPATH, "//button[contains(text(), 'Delete')]"),
        ]
        
        for by, value in indicators:
            try:
                element = self.driver.find_element(by, value)
                if element.is_displayed():
                    logging.info(f"[VERIFY] Login indicator found: {by}={value}")
                    return True
            except:
                continue
        return False
    
    def get_pending_files(self):
        """Get list of pending files"""
        try:
            self.driver.get(self.base_url)
            time.sleep(3)
            
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "table"))
            )
            
            # Find all rows with Process buttons
            file_rows = self.driver.find_elements(By.XPATH, "//table//tbody//tr")
            
            pending_files = []
            for idx, row in enumerate(file_rows):
                try:
                    filename = row.find_element(By.XPATH, "./td[1]").text
                    process_btn = row.find_element(By.XPATH, ".//button[contains(text(), 'Process')]")
                    
                    pending_files.append({
                        'filename': filename,
                        'button': process_btn,
                        'row': row,
                        'index': idx
                    })
                except Exception as e:
                    continue
            
            logging.info(f"[INFO] Found {len(pending_files)} pending files for {self.cluster_name}")
            return pending_files
            
        except Exception as e:
            logging.error(f"[ERROR] Failed to get pending files: {e}")
            return []
    
    def click_process_button(self, file_info):
        """Click Process button for a specific file"""
        try:
            self.current_state = ProcessState.CLICKING_PROCESS
            logging.info(f"[PROCESSING] File: {file_info['filename']}")
            
            button = file_info['button']
            
            # Scroll into view
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", button)
            time.sleep(1)
            
            # Check if disabled and force enable
            is_disabled = self.driver.execute_script("return arguments[0].disabled;", button)
            if is_disabled:
                logging.info(f"[INFO] Button is disabled, forcing enable...")
                self.driver.execute_script("""
                    arguments[0].removeAttribute('disabled');
                    arguments[0].style.opacity = '1';
                    arguments[0].style.cursor = 'pointer';
                """, button)
                time.sleep(0.5)
            
            # Highlight button
            self.driver.execute_script(
                "arguments[0].style.border='3px solid red'; arguments[0].style.backgroundColor='#ffebee';",
                button
            )
            time.sleep(0.5)
            
            # Click using JavaScript
            self.driver.execute_script("arguments[0].click();", button)
            
            logging.info(f"[SUCCESS] ✓ Clicked Process button for: {file_info['filename']}")
            return True
            
        except Exception as e:
            logging.error(f"[ERROR] Failed to click Process button: {e}")
            self.current_state = ProcessState.ERROR
            return False
    
    def wait_and_handle_alert(self, filename, timeout=300):
        """Wait for alert and handle it"""
        try:
            self.current_state = ProcessState.WAITING_FOR_ALERT
            logging.info(f"[WAITING] For alert (timeout: {timeout}s)...")
            
            wait = WebDriverWait(self.driver, timeout)
            
            # Wait for alert
            alert = wait.until(EC.alert_is_present())
            alert_text = alert.text
            
            logging.info(f"[ALERT] Detected: {alert_text}")
            
            self.current_state = ProcessState.HANDLING_ALERT
            time.sleep(1)
            
            # Accept alert
            alert.accept()
            logging.info(f"[SUCCESS] ✅ Alert accepted for: {filename}")
            
            time.sleep(2)
            return True
            
        except TimeoutException:
            logging.error(f"[ERROR] ⏰ Alert timeout for: {filename}")
            return False
        except Exception as e:
            logging.error(f"[ERROR] Alert handling failed: {e}")
            self.current_state = ProcessState.ERROR
            return False
    
    def cooling_period(self, minutes=10):
        """Cooling period with progress logging"""
        try:
            self.current_state = ProcessState.COOLING_DOWN
            total_seconds = minutes * 60
            
            logging.info(f"[COOLING] 🕒 Starting {minutes}-minute cooling period for {self.cluster_name}...")
            
            # Log every 30 seconds
            for remaining in range(total_seconds, 0, -30):
                mins, secs = divmod(remaining, 60)
                logging.info(f"[COOLING] ⏳ Time remaining: {mins:02d}:{secs:02d}")
                time.sleep(30)
            
            logging.info(f"[SUCCESS] ✅ Cooling period completed for {self.cluster_name}")
            self.current_state = ProcessState.IDLE
            return True
            
        except Exception as e:
            logging.error(f"[ERROR] Cooling period interrupted: {e}")
            return False
    
    def process_single_file(self, file_info):
        """Complete workflow for single file with cooling period"""
        try:
            # Step 1: Click Process button
            if not self.click_process_button(file_info):
                self.failed_files.append(file_info['filename'])
                return False
            
            # Step 2: Wait and handle alert
            if not self.wait_and_handle_alert(file_info['filename']):
                self.failed_files.append(file_info['filename'])
                logging.error(f"[ERROR] ❌ Failed to handle alert for: {file_info['filename']}")
                return False
            
            # Step 3: Mark as processed
            self.processed_files.append(file_info['filename'])
            logging.info(f"[SUCCESS] ✅ Successfully processed: {file_info['filename']}")
            
            return True
            
        except Exception as e:
            logging.error(f"[ERROR] Error processing {file_info['filename']}: {e}")
            self.failed_files.append(file_info['filename'])
            return False
    
    def run_automation(self):
        """Main automation loop"""
        try:
            if not self.initialize_browser():
                return False
            
            if not self.login():
                logging.error("[ERROR] Login failed, cannot continue")
                return False
            
            file_count = 0
            
            while True:
                # Get pending files
                pending_files = self.get_pending_files()
                
                if not pending_files:
                    logging.info(f"[SUCCESS] ✅ No more pending files for {self.cluster_name}. Automation completed!")
                    break
                
                # Process each file ONE BY ONE with cooling periods
                for file_info in pending_files:
                    file_count += 1
                    
                    logging.info(f"\n{'='*60}")
                    logging.info(f"[FILE {file_count}] Processing: {file_info['filename']}")
                    logging.info(f"{'='*60}\n")
                    
                    success = self.process_single_file(file_info)
                    
                    if success:
                        # 10-minute cooling period after successful processing
                        self.cooling_period(minutes=10)
                    else:
                        logging.warning(f"[WARNING] ⚠️ Skipping cooling period due to failure")
                    
                    # Refresh page to get updated list
                    logging.info("[INFO] Refreshing page...")
                    self.driver.refresh()
                    time.sleep(3)
                    
                    # Break inner loop to re-fetch pending files
                    break
            
            # Final report
            self.print_summary()
            return True
            
        except KeyboardInterrupt:
            logging.info("[WARNING] ⚠️ Automation stopped by user")
            self.print_summary()
            return False
        except Exception as e:
            logging.error(f"[ERROR] ❌ Fatal error: {e}")
            import traceback
            logging.error(traceback.format_exc())
            return False
        finally:
            if self.driver:
                time.sleep(3)
                self.driver.quit()
                logging.info("[INFO] Browser closed")
    
    def print_summary(self):
        """Print processing summary"""
        print("\n" + "="*60)
        print(f"PROCESSING SUMMARY - {self.cluster_name}")
        print("="*60)
        print(f"✅ Successfully Processed: {len(self.processed_files)}")
        for f in self.processed_files:
            print(f"   - {f}")
        print(f"\n❌ Failed: {len(self.failed_files)}")
        for f in self.failed_files:
            print(f"   - {f}")
        print("="*60 + "\n")


def run_multi_cluster_automation(clusters):
    """Run automation for multiple clusters"""
    print("\n" + "="*60)
    print("   MULTI-CLUSTER SMS FILE PROCESSING AUTOMATION")
    print("   Auto-Login: WebUser1 / Pass@321")
    print("   Cooling Period: 10 minutes between files")
    print("="*60 + "\n")
    
    total_processed = 0
    total_failed = 0
    
    for cluster in clusters:
        print(f"\n{'='*60}")
        print(f"Starting automation for: {cluster['name']}")
        print(f"{'='*60}\n")
        
        processor = SMSFileProcessor(
            base_url=cluster['url'],
            username=cluster.get('username'),
            password=cluster.get('password'),
            cluster_name=cluster['name']
        )
        
        success = processor.run_automation()
        
        total_processed += len(processor.processed_files)
        total_failed += len(processor.failed_files)
        
        if not success:
            logging.warning(f"[WARNING] Cluster {cluster['name']} completed with errors")
        
        time.sleep(5)
    
    # Overall summary
    print("\n" + "="*60)
    print("OVERALL SUMMARY - ALL CLUSTERS")
    print("="*60)
    print(f"Total Successfully Processed: {total_processed}")
    print(f"Total Failed: {total_failed}")
    print("="*60 + "\n")


# Main execution
if __name__ == "__main__":
    
    CLUSTERS = [
        
    ]
    
    print("\n" + "="*60)
    print("   SMS FILE PROCESSING AUTOMATION")
    print("   Auto-Login: WebUser1 / Pass@321")
    print("   Cooling Period: 10 minutes between files")
    print("="*60)
    print("\nSelect processing mode:")
    print("1. Process ALL clusters sequentially")
    print("2. Process SINGLE cluster only")
    
    choice = input("\nEnter your choice (1 or 2): ").strip()
    
    if choice == "1":
        run_multi_cluster_automation(CLUSTERS)
    elif choice == "2":
        print("\nAvailable clusters:")
        for idx, cluster in enumerate(CLUSTERS, 1):
            print(f"{idx}. {cluster['name']} - {cluster['url']}")
        
        cluster_choice = int(input("\nSelect cluster number: ")) - 1
        
        if 0 <= cluster_choice < len(CLUSTERS):
            selected_cluster = CLUSTERS[cluster_choice]
            processor = SMSFileProcessor(
                base_url=selected_cluster['url'],
                username=selected_cluster.get('username'),
                password=selected_cluster.get('password'),
                cluster_name=selected_cluster['name']
            )
            processor.run_automation()
        else:
            print("[ERROR] Invalid cluster selection")
    else:
        print("[ERROR] Invalid choice")
