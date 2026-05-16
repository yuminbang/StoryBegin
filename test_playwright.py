from playwright.sync_api import sync_playwright
import time
import os

def run():
    username = os.getenv("STORYBEGIN_TEST_USERNAME", "")
    password = os.getenv("STORYBEGIN_TEST_PASSWORD", "")
    if not username or not password:
        raise RuntimeError("请先配置 STORYBEGIN_TEST_USERNAME 和 STORYBEGIN_TEST_PASSWORD 环境变量")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={'width': 1280, 'height': 800})
        page = context.new_page()
        
        try:
            page.goto('http://localhost:3005')
            page.wait_for_load_state('networkidle')
            
            page.fill('input[type="text"]', username)
            page.fill('input[type="password"]', password)
            page.click('button:has-text("登录")')
            page.wait_for_timeout(3000)
            
            page.click('text="小说工作流"')
            page.wait_for_timeout(2000)
            
            # Click "开始/继续" or type something?
            # Let's print the visible texts of all chat suggestions or buttons
            for item in page.locator('.suggestions button, .chat-message button').all():
                print("Suggestion:", item.inner_text())
                
        except Exception as e:
            print(f"Error: {e}")
        finally:
            browser.close()

if __name__ == '__main__':
    run()
