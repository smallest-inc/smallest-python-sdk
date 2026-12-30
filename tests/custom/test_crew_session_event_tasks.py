"""Regression test: CrewSession drops event-handler tasks once they finish.

Every received event starts one task per registered handler and adds it to
``_event_tasks``. Only ``cleanup()`` removed them, so the set held every finished
task until the call ended.
"""

import asyncio
import unittest
from unittest import mock

from smallestai.atoms.crew.session import CrewSession
from smallestai.atoms.crew.task_manager import TaskManagerParams


class EventTasksTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        loop = asyncio.get_running_loop()
        self.session = CrewSession(
            websocket=mock.AsyncMock(), session_id="t", setup_handler=mock.AsyncMock(), loop=loop
        )
        self.session.task_manager.setup(TaskManagerParams(loop=loop))
        self.session._running = True

    async def _fire(self, count):
        """Fire ``count`` events and return the handler tasks they started."""
        for i in range(count):
            await self.session._call_event_handler("on_event_received", i)
        return list(self.session._event_tasks)

    async def test_finished_tasks_are_dropped(self):
        handled = []

        @self.session.on_event("on_event_received")
        async def handler(session, event):
            handled.append(event)

        tasks = await self._fire(5)
        self.assertEqual(len(tasks), 5)

        await asyncio.gather(*tasks)
        await asyncio.sleep(0)  # let the done callbacks run

        self.assertEqual(sorted(handled), [0, 1, 2, 3, 4])
        self.assertEqual(self.session._event_tasks, set())

    async def test_running_tasks_are_kept_until_they_finish(self):
        """cleanup() can only cancel the tasks it still knows about."""
        release = asyncio.Event()

        @self.session.on_event("on_event_received")
        async def handler(session, event):
            if event == 0:
                await release.wait()

        tasks = await self._fire(3)
        await asyncio.wait(tasks, return_when=asyncio.ALL_COMPLETED, timeout=0.05)

        running = [task for task in tasks if not task.done()]
        self.assertEqual(len(running), 1)
        self.assertEqual(self.session._event_tasks, set(running))

        release.set()
        await asyncio.gather(*tasks)
        await asyncio.sleep(0)
        self.assertEqual(self.session._event_tasks, set())

    async def test_cleanup_cancels_every_running_task(self):
        """Each cancelled task leaves the set while cleanup() is still looping over it."""

        @self.session.on_event("on_event_received")
        async def handler(session, event):
            await asyncio.Event().wait()

        tasks = await self._fire(3)
        await asyncio.sleep(0)  # let the handlers start

        await asyncio.wait_for(self.session.cleanup(), timeout=5)

        self.assertTrue(all(task.cancelled() for task in tasks))
        self.assertEqual(self.session._event_tasks, set())
        self.assertTrue(self.session._cleanup_complete.is_set())


if __name__ == "__main__":
    unittest.main()
