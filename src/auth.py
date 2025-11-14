from typing import Any, List
from playwright.async_api import BrowserContext


class LinkedInAuthenticator:

    @staticmethod
    async def inject_cookies(
        context: BrowserContext,
        cookies: List[dict],
        user_agent: str | None = None,
    ) -> None:
        if user_agent:
            await context.add_init_script(
                f"Object.defineProperty(navigator, 'userAgent', {{value: '{user_agent}'}})"
            )

        if cookies:
            for cookie in cookies:
                cookie_data = {
                    "name": cookie.get("name"),
                    "value": cookie.get("value"),
                }

                if cookie.get("path"):
                    cookie_data["path"] = cookie.get("path")
                if cookie.get("domain"):
                    domain = cookie.get("domain")
                    cookie_data["domain"] = domain
                    cookie_data["url"] = f"https://{domain.lstrip('.')}"
                
                if cookie.get("expirationDate"):
                    cookie_data["expires"] = int(cookie.get("expirationDate"))
                if cookie.get("secure"):
                    cookie_data["secure"] = cookie.get("secure")
                if cookie.get("httpOnly"):
                    cookie_data["httpOnly"] = cookie.get("httpOnly")
                if cookie.get("sameSite"):
                    same_site_value = cookie.get("sameSite")
                    if same_site_value == "no_restriction":
                        cookie_data["sameSite"] = "None"
                    elif same_site_value:
                        cookie_data["sameSite"] = same_site_value

                try:
                    await context.add_cookies([cookie_data])
                except Exception as e:
                    pass

    @staticmethod
    def validate_cookies(cookies: List[dict]) -> bool:
        if not cookies:
            return False

        required_fields = ["name", "value", "domain"]
        for cookie in cookies:
            if not all(field in cookie for field in required_fields):
                return False

        return True
