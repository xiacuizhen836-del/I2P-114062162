import asyncio
import threading
import time
import queue
import collections
import json
from collections import deque
from typing import Optional
from src.utils import Logger, GameSettings

try:
    import websockets
except ImportError:
    Logger.error("websockets library not installed. Run: pip install websockets")
    websockets = None

from typing import Any


class OnlineManager:
    def clear_chat_history(self):
        with self._lock:
            self._chat_messages.clear()
            self._last_chat_id = 0
            self._suppress_next_chat_update = True
    list_players: list[dict]
    player_id: int
    # WebSocket state
    _ws: Optional[Any]
    _ws_loop: Optional[asyncio.AbstractEventLoop]
    _ws_thread: Optional[threading.Thread]
    _stop_event: threading.Event
    _lock: threading.Lock
    _update_queue: queue.Queue
    _chat_out_queue: queue.Queue
    _chat_messages: collections.deque
    _last_chat_id: int

    def __init__(self):
        if websockets is None:
            Logger.error("WebSockets library not available")
            raise ImportError("websockets library required")

        self.base: str = GameSettings.ONLINE_SERVER_URL
        # Convert HTTP URL to WebSocket URL
        if self.base.startswith("http://"):
            self.ws_url = self.base.replace("http://", "ws://")
        elif self.base.startswith("https://"):
            self.ws_url = self.base.replace("https://", "wss://")
        else:
            self.ws_url = f"ws://{self.base}"

        self.player_id = -1
        self.list_players = []
        self._ws = None
        self._ws_loop = None
        self._ws_thread = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._update_queue = queue.Queue(maxsize=10)
        self._chat_out_queue = queue.Queue(maxsize=50)
        self._chat_messages = deque(maxlen=200)
        self._last_chat_id = 0
        # When a client registers, the server may send historical chat messages.
        # We suppress the first incoming 'chat_update' batch so the client
        # does not display messages from previous sessions.
        self._suppress_next_chat_update = False

        Logger.info("OnlineManager initialized")

    def enter(self):
        self.start()

    def exit(self):
        self.stop()

    def get_list_players(self) -> list[dict]:
        """Get list of players"""
        with self._lock:
            return list(self.list_players)

    def update(self, x: float, y: float, map_name: str, moving: bool = False, direction: str = "down") -> bool:
        """Queue position update (with dir / moving)."""
        if self.player_id == -1:
            return False
        try:
            self._update_queue.put_nowait({
                "x": x,
                "y": y,
                "map": map_name,
                "direction": direction,
                "moving": moving,
            })
            return True
        except queue.Full:
            return False

    def start(self) -> None:
        if self._ws_thread and self._ws_thread.is_alive():
            return

        self._stop_event.clear()

        self._ws_thread = threading.Thread(
            target=self._ws_thread_func,
            name="OnlineManagerWebSocket",
            daemon=True
        )
        self._ws_thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        # 清空聊天內容與 id 並重設 suppression flag
        self.clear_chat_history()
        if self._ws_loop and self._ws_loop.is_running():
            # Schedule stop in the event loop
            asyncio.run_coroutine_threadsafe(self._close_ws(), self._ws_loop)
        if self._ws_thread and self._ws_thread.is_alive():
            self._ws_thread.join(timeout=3)

    def _ws_thread_func(self) -> None:
        """Run WebSocket event loop in a separate thread"""
        self._ws_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._ws_loop)
        try:
            self._ws_loop.run_until_complete(self._ws_main())
        except Exception as e:
            Logger.error(f"WebSocket thread error: {e}")
        finally:
            self._ws_loop.close()
            self._ws_loop = None

    async def _close_ws(self) -> None:
        """Close WebSocket connection"""
        if self._ws:
            try:
                await self._ws.close()
            except Exception:
                pass
            self._ws = None

    async def _ws_main(self) -> None:
        """Main WebSocket connection and message handling"""
        reconnect_delay = 1.0
        max_reconnect_delay = 30.0

        while not self._stop_event.is_set():
            try:
                # Connect to WebSocket server
                async with websockets.connect(
                    self.ws_url,
                    ping_interval=20,
                    ping_timeout=10
                ) as websocket:
                    self._ws = websocket
                    Logger.info("WebSocket connected")
                    reconnect_delay = 1.0  # Reset delay on successful connection

                    # Start sender task
                    sender_task = asyncio.create_task(self._ws_sender(websocket))

                    # Handle incoming messages
                    try:
                        async for message in websocket:
                            if self._stop_event.is_set():
                                break
                            await self._handle_message(message)
                    except websockets.exceptions.ConnectionClosed:
                        Logger.warning("WebSocket connection closed")
                    finally:
                        sender_task.cancel()
                        try:
                            await sender_task
                        except asyncio.CancelledError:
                            pass

            except Exception as e:
                Logger.warning(f"WebSocket connection error: {e}, reconnecting in {reconnect_delay}s")
                await asyncio.sleep(reconnect_delay)
                reconnect_delay = min(reconnect_delay * 2, max_reconnect_delay)
            finally:
                self._ws = None
                if not self._stop_event.is_set():
                    await asyncio.sleep(0.5)

    async def _handle_message(self, message: str) -> None:
        """Handle incoming WebSocket message"""
        try:
            data = json.loads(message)
            msg_type = data.get("type")

            if msg_type == "registered":
                self.player_id = int(data.get("id", -1))
                Logger.info(f"OnlineManager registered with id={self.player_id}")
                # Always clear chat history and set suppression on registration
                self.clear_chat_history()

            elif msg_type == "players_update":
                players_data = data.get("players", {})
                with self._lock:
                    filtered = []
                    for pid_str, player_data in players_data.items():
                        pid = int(pid_str)
                        if pid != self.player_id:
                            filtered.append({
                                "id": pid,
                                "x": float(player_data.get("x", 0)),
                                "y": float(player_data.get("y", 0)),
                                "map": str(player_data.get("map", "")),
                                "direction": player_data.get("direction", "down"),
                                "moving": player_data.get("moving", False),
                            })
                    self.list_players = filtered

            elif msg_type == "chat_update":
                messages = data.get("messages", [])
                # If this is the first chat update after registration, treat
                # the batch as historical and skip adding them to local history
                # while advancing _last_chat_id to the batch maximum.
                with self._lock:
                    if getattr(self, '_suppress_next_chat_update', False):
                        max_id = self._last_chat_id
                        for m in messages:
                            try:
                                mid = int(m.get('id', max_id))
                            except Exception:
                                mid = max_id
                            if mid > max_id:
                                max_id = mid
                        self._last_chat_id = max_id
                        # turn off suppression so future chat updates are processed
                        self._suppress_next_chat_update = False
                    else:
                        for m in messages:
                            self._chat_messages.append(m)
                            mid = int(m.get("id", self._last_chat_id))
                            if mid > self._last_chat_id:
                                self._last_chat_id = mid

            elif msg_type == "error":
                Logger.warning(f"Server error: {data.get('message', 'unknown')}")

        except json.JSONDecodeError as e:
            Logger.warning(f"Failed to parse WebSocket message: {e}")
        except Exception as e:
            Logger.warning(f"Error handling WebSocket message: {e}")

    async def _ws_sender(self, websocket: Any) -> None:
        """Send updates to server via WebSocket"""
        update_interval = 0.0167  # 60 updates per second
        last_update = time.monotonic()

        while not self._stop_event.is_set():
            try:
                # Send position updates
                now = time.monotonic()
                if now - last_update >= update_interval:
                    # Collapse queue to latest entry to avoid sending stale movement
                    latest_update = None
                    try:
                        while True:
                            latest_update = self._update_queue.get_nowait()
                    except queue.Empty:
                        pass

                    if latest_update and self.player_id >= 0:
                        # HINT: This part might be helpful for direction change
                        # Maybe you can add other parameters? 
                        message = {
                            "type": "player_update",
                            "x": latest_update.get("x"),
                            "y": latest_update.get("y"),
                            "map": latest_update.get("map"),
                            "direction": latest_update.get("direction"),
                            "moving": latest_update.get("moving"),
                        }
                        await websocket.send(json.dumps(message))
                        last_update = now

                # Send chat messages
                try:
                    chat_text = self._chat_out_queue.get_nowait()
                    if self.player_id >= 0:
                        message = {
                            "type": "chat_send",
                            "text": chat_text
                        }
                        await websocket.send(json.dumps(message))
                except queue.Empty:
                    pass

                await asyncio.sleep(0.01)  # Small sleep to prevent busy waiting

            except Exception as e:
                Logger.warning(f"WebSocket send error: {e}")
                await asyncio.sleep(0.1)

    # -----------------------------
    # Chat API
    # -----------------------------
    def send_chat(self, text: str) -> bool:
        if self.player_id == -1:
            return False
        t = (text or "").strip()
        if not t:
            return False
        try:
            self._chat_out_queue.put_nowait(t)
            return True
        except queue.Full:
            return False

    def get_recent_chat(self, limit: int = 50) -> list[dict]:
        with self._lock:
            return list(self._chat_messages)[-limit:]