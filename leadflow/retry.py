"""Small bounded-retry helper with exponential backoff and an injectable sleeper."""
import time
from typing import Callable, Tuple, Type, TypeVar

T = TypeVar("T")


def retry(
    fn: Callable[[], T],
    attempts: int = 3,
    retry_on: Tuple[Type[BaseException], ...] = (Exception,),
    base_delay_s: float = 0.2,
    sleeper: Callable[[float], None] = time.sleep,
) -> T:
    """Call fn until it succeeds or attempts are exhausted (re-raises the last error)."""
    if attempts < 1:
        raise ValueError("attempts must be >= 1")
    for attempt in range(attempts):
        try:
            return fn()
        except retry_on:
            if attempt == attempts - 1:
                raise
            sleeper(base_delay_s * (2 ** attempt))
    raise AssertionError("unreachable")
