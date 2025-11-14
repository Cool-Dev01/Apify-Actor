from typing import Optional
from apify import Actor


class ScraperError(Exception):
    pass


class AuthenticationError(ScraperError):
    pass


class ProxyError(ScraperError):
    pass


class ParsingError(ScraperError):
    pass


class NavigationError(ScraperError):
    pass


class ErrorHandler:

    @staticmethod
    def handle_error(
        error: Exception,
        context: str = "",
        log_fn=None,
    ) -> None:
        if log_fn is None:
            log_fn = Actor.log.error

        error_type = type(error).__name__
        error_msg = str(error)

        if isinstance(error, AuthenticationError):
            log_fn(
                f"[Auth Error] {context}: {error_msg} - Session cookies may be invalid"
            )
        elif isinstance(error, ProxyError):
            log_fn(f"[Proxy Error] {context}: {error_msg} - Check proxy configuration")
        elif isinstance(error, ParsingError):
            log_fn(f"[Parsing Error] {context}: {error_msg} - HTML structure may have changed")
        elif isinstance(error, NavigationError):
            log_fn(f"[Navigation Error] {context}: {error_msg} - Page navigation failed")
        else:
            log_fn(f"[{error_type}] {context}: {error_msg}")

    @staticmethod
    def log_scraping_stats(
        total_leads: int,
        failed_pages: int,
        total_pages: int,
        runtime_seconds: float,
    ) -> None:
        Actor.log.info(
            f"Scraping completed: {total_leads} leads extracted, "
            f"{total_pages - failed_pages}/{total_pages} pages processed, "
            f"Runtime: {runtime_seconds:.2f}s"
        )

    @staticmethod
    def validate_input(
        cookies: list,
        search_url: str,
    ) -> tuple[bool, Optional[str]]:
        if not search_url:
            return False, "Search URL is required"

        if not search_url.startswith("https://www.linkedin.com"):
            return False, "Invalid LinkedIn URL"

        if cookies is not None and not isinstance(cookies, list):
            return False, "Cookies must be a list"

        if cookies is not None and len(cookies) > 0:
            for cookie in cookies:
                if not isinstance(cookie, dict):
                    return False, "Each cookie must be an object"
                if "name" not in cookie or "value" not in cookie:
                    return False, "Each cookie must have 'name' and 'value' fields"

        return True, None
