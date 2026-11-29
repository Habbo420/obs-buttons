"""Backend for OBS Buttons.

Talks to the WebSocket server built into OBS (version 28 and newer) on the same
device. Only uses Python's standard library, so there is nothing extra to
install on the Steam Deck.
"""

import asyncio
import base64
import hashlib
import json
import os
import struct

import decky

# Where OBS keeps its WebSocket settings, relative to the user's home folder.
CONFIG_PATHS = [
    # OBS from the Discover store (Flatpak)
    ".var/app/com.obsproject.Studio/config/obs-studio/plugin_config/obs-websocket/config.json",
    # OBS installed any other way
    ".config/obs-studio/plugin_config/obs-websocket/config.json",
]

TIMEOUT_SECONDS = 5

ACTIONS = {"StartRecord", "StopRecord", "StartStream", "StopStream"}


class OBSError(Exception):
    """A problem with a message that can be shown to the user."""


def read_obs_settings() -> list:
    """Return the WebSocket settings of every OBS install that has them."""
    found = []
    for relative in CONFIG_PATHS:
        path = os.path.join(decky.DECKY_USER_HOME, relative)
        try:
            with open(path, encoding="utf-8") as file:
                found.append(json.load(file))
        except (OSError, ValueError):
            continue
    return found


class OBSConnection:
    """One short-lived connection: connect, send some requests, disconnect."""

    def __init__(self, port: int, password: str):
        self.port = port
        self.password = password
        self.reader = None
        self.writer = None
        self.request_number = 0

    async def __aenter__(self):
        try:
            await self._handshake()
            await self._identify()
        except BaseException:
            self._close()
            raise
        return self

    async def __aexit__(self, *_):
        self._close()

    def _close(self):
        if self.writer is not None:
            # Say goodbye properly: a "close" message with code 1000 (normal).
            # The four zero bytes are the mask.
            self.writer.write(b"\x88\x82\x00\x00\x00\x00\x03\xe8")
            self.writer.close()

    async def _handshake(self):
        self.reader, self.writer = await asyncio.open_connection("127.0.0.1", self.port)
        key = base64.b64encode(os.urandom(16)).decode()
        self.writer.write(
            (
                "GET / HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{self.port}\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\n"
                "Sec-WebSocket-Version: 13\r\n"
                "Sec-WebSocket-Protocol: obswebsocket.json\r\n"
                "\r\n"
            ).encode()
        )
        reply = await self.reader.readuntil(b"\r\n\r\n")
        if b" 101 " not in reply.split(b"\r\n", 1)[0]:
            raise OBSError("Something other than OBS answered")

    async def _send_frame(self, opcode: int, payload: bytes):
        length = len(payload)
        header = bytes([0x80 | opcode])
        # The 0x80 bit means "masked", which clients are required to do.
        if length < 126:
            header += bytes([0x80 | length])
        elif length < 65536:
            header += bytes([0x80 | 126]) + struct.pack(">H", length)
        else:
            header += bytes([0x80 | 127]) + struct.pack(">Q", length)
        mask = os.urandom(4)
        masked = bytes(byte ^ mask[i % 4] for i, byte in enumerate(payload))
        self.writer.write(header + mask + masked)
        await self.writer.drain()

    async def _send(self, op: int, data: dict):
        await self._send_frame(0x1, json.dumps({"op": op, "d": data}).encode())

    async def _receive(self) -> dict:
        message = b""
        while True:
            first, second = await self.reader.readexactly(2)
            opcode = first & 0x0F
            length = second & 0x7F
            if length == 126:
                length = struct.unpack(">H", await self.reader.readexactly(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", await self.reader.readexactly(8))[0]
            payload = await self.reader.readexactly(length)

            if opcode == 0x8:  # close
                code = struct.unpack(">H", payload[:2])[0] if len(payload) >= 2 else 0
                if code == 4009:
                    raise OBSError("OBS rejected the password. Restart OBS and try again")
                raise OBSError("OBS closed the connection")
            if opcode == 0x9:  # ping
                await self._send_frame(0xA, payload)
                continue
            if opcode == 0xA:  # pong
                continue

            message += payload
            if first & 0x80:  # last piece of the message
                return json.loads(message)

    async def _identify(self):
        hello = await self._receive()
        reply = {"rpcVersion": 1, "eventSubscriptions": 0}
        challenge = hello["d"].get("authentication")
        if challenge:
            secret = base64.b64encode(
                hashlib.sha256((self.password + challenge["salt"]).encode()).digest()
            ).decode()
            reply["authentication"] = base64.b64encode(
                hashlib.sha256((secret + challenge["challenge"]).encode()).digest()
            ).decode()
        await self._send(1, reply)
        if (await self._receive()).get("op") != 2:
            raise OBSError("OBS did not accept the connection")

    async def request(self, request_type: str) -> dict:
        self.request_number += 1
        request_id = str(self.request_number)
        await self._send(6, {"requestType": request_type, "requestId": request_id})
        while True:
            message = await self._receive()
            if message.get("op") == 7 and message["d"].get("requestId") == request_id:
                break
        status = message["d"]["requestStatus"]
        if not status["result"]:
            if status.get("code") == 207:
                raise OBSError("OBS is still starting up")
            reason = status.get("comment") or f"error {status.get('code')}"
            raise OBSError(f"OBS said no: {reason}")
        return message["d"].get("responseData") or {}


async def with_obs(work):
    """Connect to OBS, run `work(connection)` and return its result."""
    settings = read_obs_settings()
    if not settings:
        raise OBSError("No OBS settings found. Enable the WebSocket server in OBS")
    enabled = [s for s in settings if s.get("server_enabled")]
    if not enabled:
        raise OBSError("Turn on Tools > WebSocket Server Settings in OBS")

    async def attempt(config):
        port = config.get("server_port", 4455)
        password = config.get("server_password", "")
        async with OBSConnection(port, password) as obs:
            return await work(obs)

    problem = None
    for config in enabled:
        try:
            return await asyncio.wait_for(attempt(config), TIMEOUT_SECONDS)
        except OBSError as error:
            problem = error
        except asyncio.TimeoutError:
            problem = OBSError("OBS is not responding")
        except (OSError, asyncio.IncompleteReadError):
            problem = problem or OBSError("OBS is not running")
    raise problem


async def read_status(obs: OBSConnection) -> dict:
    record = await obs.request("GetRecordStatus")
    stream = await obs.request("GetStreamStatus")
    return {
        "ok": True,
        "recording": record["outputActive"],
        "paused": record.get("outputPaused", False),
        "record_ms": record.get("outputDuration", 0),
        "streaming": stream["outputActive"],
        "reconnecting": stream.get("outputReconnecting", False),
        "stream_ms": stream.get("outputDuration", 0),
    }


class Plugin:
    async def get_status(self) -> dict:
        try:
            return await with_obs(read_status)
        except OBSError as error:
            return {"ok": False, "error": str(error)}
        except Exception:
            decky.logger.exception("Could not read the OBS status")
            return {"ok": False, "error": "Unexpected problem, see the plugin log"}

    async def send_action(self, action: str) -> dict:
        if action not in ACTIONS:
            return {"ok": False, "error": "Unknown action"}
        try:
            await with_obs(lambda obs: obs.request(action))
            decky.logger.info("Sent %s", action)
            return {"ok": True}
        except OBSError as error:
            decky.logger.warning("%s failed: %s", action, error)
            return {"ok": False, "error": str(error)}
        except Exception:
            decky.logger.exception("%s failed", action)
            return {"ok": False, "error": "Unexpected problem, see the plugin log"}

    async def _main(self):
        decky.logger.info("OBS Buttons loaded")

    async def _unload(self):
        decky.logger.info("OBS Buttons unloaded")
