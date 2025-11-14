from __future__ import annotations

import asyncio
import time
from typing import Any, Optional
from apify import Actor
from playwright.async_api import async_playwright, Page

from .parser import LinkedInParser
from .proxy import ProxyManager
from .pagination import PaginationHandler
from .delays import DelayManager
from .errors import ErrorHandler, AuthenticationError, ParsingError, NavigationError


async def scroll_to_load_all_results(page: Page, target_count: int = 25, max_scrolls: int = 20) -> None:
    Actor.log.info(f"Scrolling to load all {target_count} items on the page...")
    
    page_info = await page.evaluate("""
        () => ({
            innerHeight: window.innerHeight,
            scrollHeight: document.documentElement.scrollHeight,
            offsetHeight: document.body.offsetHeight,
            itemCount: document.querySelectorAll('[data-x-search-result]').length
        })
    """)
    Actor.log.info(f"Page info - Viewport height: {page_info['innerHeight']}, "
                   f"Content height: {page_info['scrollHeight']}, "
                   f"Initial items: {page_info['itemCount']}")
    
    for scroll_attempt in range(max_scrolls):
        scroll_result = await page.evaluate("""
            () => {
                window.scrollBy(0, window.innerHeight);
                return {
                    scrollY: window.scrollY,
                    scrollHeight: document.documentElement.scrollHeight
                };
            }
        """)
        await asyncio.sleep(0.5)
        
        current_count = await page.evaluate(
            "document.querySelectorAll('[data-x-search-result]').length"
        )
        Actor.log.info(f"Scroll {scroll_attempt + 1}: scrollY={scroll_result['scrollY']}, "
                       f"{current_count} items loaded")
        
        if current_count >= target_count:
            Actor.log.info(f"Reached target count of {target_count} items")
            break
        
        is_at_bottom = await page.evaluate(
            "(window.innerHeight + window.scrollY) >= document.documentElement.scrollHeight"
        )
        if is_at_bottom:
            Actor.log.info(f"Reached bottom of page with {current_count} items")
            break
    
    await asyncio.sleep(1)


async def main() -> None:
    start_time = time.time()
    total_leads = 0
    failed_pages = 0
    page_count = 0

    async with Actor:
        actor_input = await Actor.get_input() or {}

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
            Actor.log.error(f"Invalid input: {error_msg}")
            await Actor.exit()

        proxy_url = await ProxyManager.get_proxy_url(proxy_config)
        if cookies and len(cookies) > 0:
            Actor.log.info("Cookies provided - skipping proxy to avoid IP mismatch issues")
            proxy_url = None
        elif proxy_config.get("useApifyProxy") and not proxy_url:
            Actor.log.warning("Apify proxy requested but failed to initialize, continuing without proxy")
        elif proxy_url:
            Actor.log.info(f"Using proxy: {proxy_url.split('?')[0]}")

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

                Actor.log.info(f"Starting scrape from: {search_url}")

                for attempt in range(3):
                    try:
                        response = await page.goto(search_url, wait_until="load", timeout=60000)
                        if response:
                            Actor.log.info(f"Page response status: {response.status}")
                        await page.wait_for_load_state("domcontentloaded", timeout=30000)

                        Actor.log.info("Waiting for JavaScript rendering (15 seconds)...")
                        await asyncio.sleep(15)

                        try:
                            import os
                            os.makedirs('./apify_storage/datasets/default', exist_ok=True)
                            screenshot_path = './apify_storage/datasets/default/search_results_screenshot.png'
                            await page.screenshot(path=screenshot_path)
                            Actor.log.info(f"Search results screenshot saved: {screenshot_path}")
                        except Exception as e:
                            Actor.log.warning(f"Could not save screenshot: {str(e)}")

                        await scroll_to_load_all_results(page, target_count=25)

                        break
                    except Exception as e:
                        error_str = str(e)
                        Actor.log.warning(f"Navigation attempt {attempt + 1} failed: {error_str}")
                        if attempt < 2:
                            Actor.log.info(f"Retrying in 5s...")
                            await asyncio.sleep(5)
                        else:
                            raise

                current_page = 1

                while True:
                    page_count += 1
                    Actor.log.info(f"Processing page {current_page}...")

                    try:
                        page_html = await page.content()
                        Actor.log.info(f"Page HTML size: {len(page_html)} bytes")

                        if "data-x-search-result" in page_html:
                            Actor.log.info("✓ Page contains data-x-search-result markers")
                        else:
                            Actor.log.warning("✗ Page does NOT contain data-x-search-result markers")

                        if "artdeco-entity-lockup" in page_html:
                            Actor.log.info("✓ Page contains artdeco-entity-lockup elements")
                        else:
                            Actor.log.warning("✗ Page does NOT contain artdeco-entity-lockup elements")

                        leads = await LinkedInParser.extract_leads_from_search_results(page)
                        Actor.log.info(f"Extracted {len(leads)} leads from page {current_page}")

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
                            Actor.log.info("Pagination complete or max pages reached")
                            break

                        if not await PaginationHandler.click_next_page(page):
                            Actor.log.info("Could not navigate to next page")
                            break

                        Actor.log.info("Waiting for next page JavaScript rendering (15 seconds)...")
                        await asyncio.sleep(15)

                        await scroll_to_load_all_results(page, target_count=25)

                        current_page += 1

                    except Exception as e:
                        failed_pages += 1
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
        ErrorHandler.log_scraping_stats(total_leads, failed_pages, page_count, runtime)

        Actor.log.info(f"Scraping completed. Total leads: {total_leads}")
