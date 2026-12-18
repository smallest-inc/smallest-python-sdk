"""Regression test: a hang-up cancels the turn in flight.

CrewNode.stop() cleared _running and then called its cancel helper, which reached the
task manager through the `task_manager` property. That property returns None once
_running is False, so the cancel was skipped every time. A turn in flight when the
caller hung up kept streaming from the LLM (and running its tools) to the end, and
CrewSession.cleanup() waited for it, so the session outlived the call by the rest of
the turn.
"""

import asyncio
import unittest

from fastapi import WebSocketDisconnect

from smallestai.atoms.crew.nodes import OutputCrewNode
from smallestai.atoms.crew.session import CrewSession

INIT = {
    "type": "system.init",
    "version": "1",
    "session_context": {"initial_variables": {}, "conversation_type": "webcall"},
}
LLM_REQUEST = {"type": "system.llm.request", "messages": [{"role": "user", "content": "hello"}]}
HANG_UP = None


class _PlatformSocket:
    """The platform's end of the crew websocket, scripted by the test."""

    def __init__(self):
        self.frames = asyncio.Queue()

    async def accept(self):
        return None

    async def receive_json(self, mode="binary"):
        frame = await self.frames.get()
        if frame is HANG_UP:
            raise WebSocketDisconnect()
        return frame

    async def send_bytes(self, data):
        return None

    async def close(self, code=1000):
        return None


class _StreamingNode(OutputCrewNode):
    """Streams one token, then waits on an LLM that never sends the next one."""

    def __init__(self):
        super().__init__(name="streaming")
        self.streaming = asyncio.Event()
        self.cancelled = False

    async def generate_response(self):
        yield "first"
        self.streaming.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        yield "never"


class HangUpCancelsTurnTest(unittest.IsolatedAsyncioTestCase):
    async def test_hang_up_mid_turn_ends_the_session(self):
        socket = _PlatformSocket()
        node = _StreamingNode()

        async def setup(session: CrewSession):
            session.add_node(node)
            await session.start()
            await session.wait_until_complete()

        session = CrewSession(websocket=socket, session_id="t", setup_handler=setup)
        call = asyncio.create_task(session.initialize())  # what AtomsCrewApp runs per call
        await socket.frames.put(INIT)
        await socket.frames.put(LLM_REQUEST)
        await node.streaming.wait()

        await socket.frames.put(HANG_UP)
        try:
            await asyncio.wait_for(call, timeout=1.0)
        except asyncio.TimeoutError:
            self.fail("session still open 1 s after the hang-up: the turn in flight was not cancelled")

        self.assertTrue(node.cancelled)


if __name__ == "__main__":
    unittest.main()
