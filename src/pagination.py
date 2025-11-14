from typing import Optional
from playwright.async_api import Page


class PaginationHandler:

    @staticmethod
    async def has_next_page(page: Page) -> bool:
        try:
            next_buttons = [
                '[aria-label="View next page"]',
                'button[aria-disabled="false"][data-test-id="pagination-next"]',
                'a[data-test-id="pagination-next"]',
                'button:has-text("Next")',
            ]

            for selector in next_buttons:
                try:
                    element = page.locator(selector)
                    is_visible = await element.is_visible()
                    is_enabled = not await element.is_disabled()
                    if is_visible and is_enabled:
                        return True
                except Exception:
                    continue

            return False
        except Exception as e:
            return False

    @staticmethod
    async def click_next_page(page: Page) -> bool:
        try:
            next_buttons = [
                '[aria-label="View next page"]',
                'button[aria-disabled="false"][data-test-id="pagination-next"]',
                'a[data-test-id="pagination-next"]',
                'button:has-text("Next")',
            ]

            for selector in next_buttons:
                try:
                    element = page.locator(selector)
                    is_visible = await element.is_visible()
                    if is_visible:
                        await element.click()
                        await page.wait_for_load_state("networkidle")
                        return True
                except Exception:
                    continue

            return False
        except Exception as e:
            return False

    @staticmethod
    async def get_current_page_number(page: Page) -> int:
        try:
            pagination_elements = [
                '[data-test-id="pagination"]',
                '[data-testid="pagination"]',
                '.paginate',
            ]

            for selector in pagination_elements:
                try:
                    text = await page.locator(selector).text_content()
                    if text:
                        import re

                        match = re.search(r"Page\s+(\d+)", text)
                        if match:
                            return int(match.group(1))
                        match = re.search(r"(\d+)\s+of\s+\d+", text)
                        if match:
                            return int(match.group(1))
                except Exception:
                    continue

            return 1
        except Exception as e:
            return 1

    @staticmethod
    async def should_continue_pagination(
        current_page: int,
        max_pages: int,
        has_next: bool,
    ) -> bool:
        if not has_next:
            return False

        if max_pages <= 0:
            return True

        return current_page < max_pages
