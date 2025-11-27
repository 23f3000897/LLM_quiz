from playwright.sync_api import sync_playwright

def scrape_page_content_sync(url: str) -> str | None:
    """
    Uses Playwright's SYNC API to navigate to a URL and return the HTML.
    This function is designed to be run in a separate thread.
    """
    print(f"Navigating to {url} with a headless browser (sync)...")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(url, wait_until="networkidle", timeout=60000) # 60 seconds
            content = page.content()
            browser.close()
            print("Successfully scraped page content (sync).")
            return content
    except Exception as e:
        print(f"FATAL: Playwright (sync) failed to scrape URL '{url}': {e}")
        return None