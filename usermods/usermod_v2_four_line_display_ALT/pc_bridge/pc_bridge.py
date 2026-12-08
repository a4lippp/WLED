#!/usr/bin/env python3
"""Send Windows PC telemetry/media sessions to the WLED 4LineDisplay usermod."""

import argparse
import asyncio
import json
import logging
import socket
import subprocess
import sys
import unicodedata

import psutil
from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager


STATUS_PORT = 4210
LISTEN_PORT = 4211
POLL_INTERVAL_SECONDS = 1.0
COMMANDS = {
    "previous": "try_skip_previous_async",
    "playpause": "try_toggle_play_pause_async",
    "next": "try_skip_next_async",
}


def display_text(value, limit):
    """Return bounded printable ASCII for the OLED's built-in font."""
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = text.encode("ascii", "ignore").decode("ascii")
    text = " ".join(text.replace("\r", " ").replace("\n", " ").split())
    return text[:limit]


def gpu_usage_percent():
    """Read NVIDIA GPU utilization when nvidia-smi is installed."""
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
            check=True,
            capture_output=True,
            text=True,
            timeout=1,
        )
        return max(0, min(100, int(result.stdout.splitlines()[0].strip())))
    except (FileNotFoundError, IndexError, ValueError, subprocess.SubprocessError):
        return None


class MediaController:
    def __init__(self):
        self.manager = None
        self.active_session = None

    async def connect(self):
        self.manager = await GlobalSystemMediaTransportControlsSessionManager.request_async()

    async def snapshot(self):
        selected = None
        selected_properties = None
        selected_playing = False

        for session in self.manager.get_sessions():
            try:
                properties = await session.try_get_media_properties_async()
                playback = session.get_playback_info().playback_status
            except Exception as error:
                logging.warning("Could not read a Windows media session: %s", error)
                continue

            playback_name = getattr(playback, "name", str(playback)).lower()
            playing = "playing" in playback_name
            if selected is None or (playing and not selected_playing):
                selected = session
                selected_properties = properties
                selected_playing = playing
            if playing:
                break

        self.active_session = selected
        if selected is None:
            return {"title": "", "artist": "", "player": "", "playing": False}

        app_id = getattr(selected, "source_app_user_model_id", "") or ""
        player_name = app_id.rsplit("!", 1)[-1].replace("_", " ").replace("-", " ")
        return {
            "title": display_text(selected_properties.title, 48),
            "artist": display_text(selected_properties.artist, 32),
            "player": display_text(player_name or "Media", 20),
            "playing": selected_playing,
        }

    async def handle_command(self, command):
        method_name = COMMANDS.get(command)
        if not method_name or self.active_session is None:
            return
        try:
            accepted = await getattr(self.active_session, method_name)()
            if not accepted:
                logging.info("The active media session rejected %s.", command)
        except Exception as error:
            logging.warning("Could not send media command %s: %s", command, error)


class BridgeProtocol(asyncio.DatagramProtocol):
    def __init__(self, esp_ip, controller):
        self.esp_ip = esp_ip
        self.controller = controller
        self.transport = None

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, address):
        if address[0] != self.esp_ip or len(data) > 128:
            return
        try:
            message = json.loads(data.decode("ascii"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        command = message.get("cmd") if isinstance(message, dict) else None
        if command in COMMANDS:
            asyncio.create_task(self.controller.handle_command(command))

    def error_received(self, error):
        logging.warning("UDP bridge socket error: %s", error)


async def run_bridge(esp_ip, status_port, listen_port):
    controller = MediaController()
    await controller.connect()
    loop = asyncio.get_running_loop()
    transport, _ = await loop.create_datagram_endpoint(
        lambda: BridgeProtocol(esp_ip, controller),
        local_addr=("0.0.0.0", listen_port),
    )
    udp = transport
    gpu_value = None
    gpu_sample_at = 0.0
    psutil.cpu_percent(interval=None)
    logging.info("Sending PC status to %s:%d; listening on UDP %d.", esp_ip, status_port, listen_port)

    try:
        while True:
            now = loop.time()
            if now - gpu_sample_at >= 5:
                gpu_value = gpu_usage_percent()
                gpu_sample_at = now

            media = await controller.snapshot()
            packet = {
                "kind": "status",
                "host": display_text(socket.gethostname(), 20),
                "cpu": max(0, min(100, round(psutil.cpu_percent(interval=None)))),
                "ram": max(0, min(100, round(psutil.virtual_memory().percent))),
                "gpu": gpu_value,
                "fps": None,
                "title": media["title"],
                "artist": media["artist"],
                "player": media["player"],
                "playing": media["playing"],
            }
            udp.sendto(json.dumps(packet, separators=(",", ":"), ensure_ascii=True).encode("ascii"), (esp_ip, status_port))
            await asyncio.sleep(POLL_INTERVAL_SECONDS)
    finally:
        udp.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--esp-ip", required=True, help="IPv4 address of the WLED controller")
    parser.add_argument("--udp-port", type=int, default=STATUS_PORT, help="WLED status UDP port (default: 4210)")
    parser.add_argument("--listen-port", type=int, default=LISTEN_PORT, help="UDP port for button commands")
    args = parser.parse_args()
    try:
        esp_ip = socket.gethostbyname(args.esp_ip)
    except OSError as error:
        parser.error("Could not resolve --esp-ip: {}".format(error))
    if not 1 <= args.listen_port <= 65535:
        parser.error("--listen-port must be between 1 and 65535")
    if not 1 <= args.udp_port <= 65535:
        parser.error("--udp-port must be between 1 and 65535")
    if sys.platform != "win32":
        parser.error("This bridge uses Windows media sessions and only runs on Windows.")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        asyncio.run(run_bridge(esp_ip, args.udp_port, args.listen_port))
    except KeyboardInterrupt:
        logging.info("PC bridge stopped.")


if __name__ == "__main__":
    main()
