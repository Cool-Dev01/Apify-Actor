from typing import Any, Dict, Optional


class ProxyManager:

    @staticmethod
    async def get_proxy_url(proxy_config: Optional[Dict[str, Any]]) -> Optional[str]:
        if not proxy_config:
            return None

        use_apify_proxy = proxy_config.get("useApifyProxy", False)

        if use_apify_proxy:
            try:
                from apify import Actor
                proxy_groups = proxy_config.get("apifyProxyGroups", [])
                if not proxy_groups:
                    proxy_groups = ["RESIDENTIAL"]

                proxy_url = Actor.create_proxy_url(proxy_groups=proxy_groups)
                return proxy_url
            except AttributeError:
                proxy_groups = proxy_config.get("apifyProxyGroups", ["RESIDENTIAL"])
                groups_str = ",".join(proxy_groups) if proxy_groups else "RESIDENTIAL"
                proxy_url = f"http://proxy.apify.com:8086?groups={groups_str}"
                return proxy_url

        return None

    @staticmethod
    def get_browser_launch_options(
        proxy_url: Optional[str],
    ) -> Dict[str, Any]:
        options = {
            "args": ["--disable-gpu", "--no-sandbox"],
        }

        if proxy_url:
            options["proxy"] = {
                "server": proxy_url,
            }

        return options

    @staticmethod
    async def validate_proxy_config(
        proxy_config: Optional[Dict[str, Any]],
    ) -> bool:
        if not proxy_config:
            return True

        use_apify_proxy = proxy_config.get("useApifyProxy", False)

        if use_apify_proxy:
            try:
                proxy_url = await ProxyManager.get_proxy_url(proxy_config)
                return proxy_url is not None
            except Exception as e:
                return False

        return True
