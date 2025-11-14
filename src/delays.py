import asyncio
import random
from typing import Optional


class DelayManager:

    @staticmethod
    async def apply_delay(
        min_delay: int = 5,
        max_delay: int = 30,
        add_jitter: bool = True,
    ) -> None:
        delay = min_delay

        if max_delay > min_delay:
            delay = random.uniform(min_delay, max_delay)

        if add_jitter:
            jitter = random.uniform(0.8, 1.2)
            delay = delay * jitter

        await asyncio.sleep(delay)

    @staticmethod
    async def apply_page_delay(page_number: int, base_delay: int = 2) -> None:
        delay = base_delay * (page_number / 5)
        delay = min(delay, 30)
        await asyncio.sleep(delay)

    @staticmethod
    def calculate_backoff_delay(
        retry_count: int,
        base_delay: int = 5,
        max_delay: int = 300,
    ) -> int:
        delay = min(base_delay * (2 ** retry_count), max_delay)
        jitter = random.uniform(0.8, 1.2)
        return int(delay * jitter)

    @staticmethod
    async def apply_exponential_backoff(
        retry_count: int,
        base_delay: int = 5,
        max_delay: int = 300,
    ) -> None:
        delay = DelayManager.calculate_backoff_delay(
            retry_count, base_delay, max_delay
        )
        await asyncio.sleep(delay)
