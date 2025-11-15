from __future__ import annotations

import asyncio
import os
import random
import time
from typing import Any, Optional
from apify import Actor
from playwright.async_api import async_playwright, Page

from .input_handler import InputHandler
from .parser import LinkedInParser
from .proxy import ProxyManager
from .pagination import PaginationHandler
from .delays import DelayManager
from .errors import ErrorHandler, AuthenticationError, ParsingError, NavigationError


async def scroll_and_wait_for_items(page: Page, target_count: int = 25, max_scrolls: int = 30) -> None:
    print(f"Scrolling to load all {target_count} items...")
    
    for scroll_num in range(max_scrolls):
        current_count = await page.evaluate(
            "document.querySelectorAll('[data-x-search-result]').length"
        )
        print(f"Scroll {scroll_num}: {current_count} items loaded")
        
        if current_count >= target_count:
            print(f"Reached target of {target_count} items!")
            break
        
        await page.evaluate("window.scrollBy(0, 300)")
        await asyncio.sleep(2)
    
    final_count = await page.evaluate(
        "document.querySelectorAll('[data-x-search-result]').length"
    )
    print(f"Final count: {final_count} items loaded")


async def main() -> None:
    start_time = time.time()
    total_leads = 0
    failed_pages = 0
    page_count = 0

    async with Actor:
        actor_input = await InputHandler.get_input()

        cookies = actor_input.get("cookies", [])
        user_agent = actor_input.get(
            "userAgent",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        )
        search_url = actor_input.get("searchUrl")
        max_pages = actor_input.get("maxPages", 0)
        min_delay = actor_input.get("minDelay", 5)
        max_delay = actor_input.get("maxDelay", 30)
        proxy_config = actor_input.get("proxy", {})

        is_valid, error_msg = ErrorHandler.validate_input(cookies, search_url)
        if not is_valid:
            print(f"Invalid input: {error_msg}")
            await Actor.exit()

        proxy_url = await ProxyManager.get_proxy_url(proxy_config)
        if cookies and len(cookies) > 0:
            print("Cookies provided - skipping proxy to avoid IP mismatch issues")
            proxy_url = None
        elif proxy_config.get("useApifyProxy") and not proxy_url:
            print("Apify proxy requested but failed to initialize, continuing without proxy")
        elif proxy_url:
            print(f"Using proxy: {proxy_url.split('?')[0]}")

        browser_launch_options = ProxyManager.get_browser_launch_options(proxy_url)

        # Convert cookies to Playwright format
        playwright_cookies = []
        for c in cookies:
            pc = {
                'name': c['name'],
                'value': c['value'],
                'domain': c['domain'],
                'path': c.get('path', '/'),
                'secure': c.get('secure', False),
                'httpOnly': c.get('httpOnly', False),
            }
            if 'expirationDate' in c:
                pc['expires'] = int(c['expirationDate'])
            same = c.get('sameSite')
            if same == 'no_restriction' or same is None:
                pc['sameSite'] = 'None'
            elif same in ['Strict', 'Lax']:
                pc['sameSite'] = same
            playwright_cookies.append(pc)

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(**browser_launch_options)
                context = await browser.new_context(
                    user_agent=user_agent,
                    viewport={"width": 1920, "height": 1080}
                )
                await context.add_cookies(playwright_cookies)
                page = await context.new_page()

                print(f"Starting scrape from: {search_url}")

                for attempt in range(3):
                    try:
                        response = await page.goto(search_url, wait_until="load", timeout=60000)
                        if response:
                            print(f"Page response status: {response.status}")
                        await page.wait_for_load_state("domcontentloaded", timeout=30000)

                        try:
                            os.makedirs('./apify_storage/datasets/default', exist_ok=True)
                            screenshot_path = './apify_storage/datasets/default/search_results_screenshot.png'
                            await page.screenshot(path=screenshot_path)
                            print(f"Search results screenshot saved: {screenshot_path}")
                        except Exception as e:
                            print(f"Could not save screenshot: {str(e)}")

                        await scroll_and_wait_for_items(page, target_count=25)

                        break
                    except Exception as e:
                        error_str = str(e)
                        print(f"Navigation attempt {attempt + 1} failed: {error_str}")
                        if attempt < 2:
                            print(f"Retrying in 5s...")
                            await asyncio.sleep(5)
                        else:
                            raise

                current_page = 1

                while True:
                    page_count += 1
                    print(f"\n=== PAGE {current_page} ===")

                    try:
                        page_html = await page.content()
                        print(f"Page HTML size: {len(page_html)} bytes")

                        try:
                            os.makedirs("debug", exist_ok=True)
                            html_path = f"debug/debug_page_{current_page}.html"
                            with open(html_path, "w", encoding="utf-8") as f:
                                f.write(page_html)
                            screenshot_path = f"debug/page_{current_page}.png"
                            await page.screenshot(path=screenshot_path, full_page=True)
                            print(f"Debug artifacts saved: {html_path}, {screenshot_path}")
                        except Exception as e:
                            print(f"Could not save debug artifacts: {str(e)}")

                        if "data-x-search-result" in page_html:
                            print("✓ Page contains data-x-search-result markers")
                        else:
                            print("✗ Page does NOT contain data-x-search-result markers")

                        if "artdeco-entity-lockup" in page_html:
                            print("✓ Page contains artdeco-entity-lockup elements")
                        else:
                            print("✗ Page does NOT contain artdeco-entity-lockup elements")

                        leads = await LinkedInParser.extract_leads_from_search_results(page)
                        print(f"Parsed {len(leads)} results.")

                        for lead in leads:
                            try:
                                await Actor.push_data(lead)
                                total_leads += 1
                            except Exception as e:
                                ErrorHandler.handle_error(
                                    ParsingError(f"Failed to push lead data: {str(e)}"),
                                    f"Lead on page {current_page}",
                                )

                        await DelayManager.apply_delay(min_delay, max_delay)

                        has_next = await PaginationHandler.has_next_page(page)

                        if not await PaginationHandler.should_continue_pagination(
                            current_page, max_pages, has_next
                        ):
                            print("No Next button → scraping finished.")
                            break

                        if not await PaginationHandler.click_next_page(page):
                            print("Could not navigate to next page")
                            break
                        
                        print("Clicking next...")
                        delay = random.randint(min_delay + 2, max_delay + 5)
                        print(f"Sleeping {delay}s for next page load...")

                        await scroll_and_wait_for_items(page, target_count=25)

                        current_page += 1

                    except Exception as e:
                        failed_pages += 1
                        print(f"Error processing page {current_page}: {str(e)}")
                        ErrorHandler.handle_error(
                            NavigationError(f"Error processing page {current_page}: {str(e)}"),
                            f"Page {current_page}",
                        )

                        if current_page > 3:
                            break
                        await DelayManager.apply_exponential_backoff(1)

            await page.close()
            await context.close()
            await browser.close()

        except Exception as e:
            ErrorHandler.handle_error(e, "Browser initialization")
            await Actor.exit()

        runtime = time.time() - start_time
        
        print("\n=== DONE ===")
        print(f"TOTAL RESULTS: {total_leads}")
        
        ErrorHandler.log_scraping_stats(total_leads, failed_pages, page_count, runtime)
