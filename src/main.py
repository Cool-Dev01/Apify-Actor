from __future__ import annotations

import asyncio
import json
import os
import random
from datetime import datetime
from apify import Actor
from playwright.async_api import async_playwright, Page

from .input_handler import InputHandler
from .parser import LinkedInParser


async def scroll_linkedin_results(page: Page, page_num: int) -> None:
    print(f"Scrolling page {page_num}...")
    
    scroll_selector = "#search-results-container"
    fallbacks = [
        "#search-results-container",
        "div[data-test-search-results-container]",
        "div.overflow-y-auto",
        "ul.reusable-search__entity-result-list",
        "body",
    ]
    
    for sel in fallbacks:
        try:
            if await page.query_selector(sel):
                scroll_selector = sel
                break
        except:
            continue
    
    prev_height = -1
    same_count = 0
    
    while True:
        await page.evaluate(
            """
            (sel) => {
                const el = document.querySelector(sel);
                if (el) el.scrollBy(0, 350);
                else window.scrollBy(0, 350);
            }
            """,
            scroll_selector
        )
        
        await page.wait_for_timeout(random.randint(700, 1200))
        await page.wait_for_timeout(200)
        
        new_height = await page.evaluate(
            """
            (sel) => {
                const el = document.querySelector(sel);
                return el ? el.scrollHeight : document.body.scrollHeight;
            }
            """,
            scroll_selector
        )
        
        if new_height == prev_height:
            same_count += 1
        else:
            same_count = 0
        
        if same_count >= 6:
            print("Scrolling finished.")
            return
        
        prev_height = new_height


async def main() -> None:
    async with Actor:
        inp = await InputHandler.get_input()

        cookies = inp.get("cookie") or inp.get("cookies", [])
        if isinstance(cookies, str):
            cookies = json.loads(cookies)

        search_url = inp.get("searchUrl")
        user_agent = inp.get("userAgent")
        min_delay = inp.get("minDelay", 5)
        max_delay = inp.get("maxDelay", 20)

        playwright_cookies = []
        for c in cookies:
            pc = {
                "name": c["name"],
                "value": c["value"],
                "domain": c["domain"],
                "path": c["path"],
                "secure": c.get("secure", False),
                "httpOnly": c.get("httpOnly", False),
            }
            if "expirationDate" in c:
                pc["expires"] = int(c["expirationDate"])
            playwright_cookies.append(pc)

        print("Starting Playwright...")
        os.makedirs("debug", exist_ok=True)

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent=user_agent,
                locale="en-US",
                timezone_id="America/New_York"
            )
            await context.add_cookies(playwright_cookies)
            page = await context.new_page()

            await page.goto(search_url)
            await page.wait_for_load_state("load")
            await page.wait_for_timeout(5000)

            all_results = []
            page_num = 1

            while True:
                print(f"\n=== PAGE {page_num} ===")

                await scroll_linkedin_results(page, page_num)

                html = await page.content()
                with open(f"debug/debug_page_{page_num}.html", "w", encoding="utf-8") as f:
                    f.write(html)
                await page.screenshot(path=f"debug/page_{page_num}.png", full_page=True)

                parsed = LinkedInParser.parse_linkedin_search(html)
                print(f"Parsed {len(parsed)} results.")
                all_results.extend(parsed)

                next_btn = page.locator('button[aria-label="Next"]').first
                if await next_btn.count() == 0 or not await next_btn.is_enabled():
                    print("No Next button → scraping finished.")
                    break

                print("Clicking next...")
                await next_btn.scroll_into_view_if_needed()
                await next_btn.click()

                delay = random.randint(min_delay + 2, max_delay + 5)
                print(f"Sleeping {delay}s for next page load...")
                await asyncio.sleep(delay)

                page_num += 1

            await browser.close()

        summary = {
            "totalResults": len(all_results),
            "pages": page_num,
            "timestamp": datetime.now().isoformat()
        }

        await Actor.push_data(all_results)
        await Actor.set_value("summary", summary)

        print("\n=== DONE ===")
        print(f"TOTAL RESULTS: {len(all_results)}")
