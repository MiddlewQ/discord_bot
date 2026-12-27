import asyncio
from collections.abc import Awaitable, Callable


class AsyncioTimer:
    """Timer that runs its callback in an asyncio task."""

    def __init__(self):
        self._task: asyncio.Task | None = None

    def start(self, seconds: int, callback: Callable[[], Awaitable[None]]) -> None:
        self.cancel()
        self._task = asyncio.create_task(self._run(seconds, callback))

    def cancel(self) -> None:
        task, self._task = self._task, None

        # The callback may end the session, which cancels the timer from inside its own task
        if task is not None and task is not asyncio.current_task():
            task.cancel()

    async def _run(self, seconds: int, callback: Callable[[], Awaitable[None]]) -> None:
        await asyncio.sleep(seconds)
        await callback()
