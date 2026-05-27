"""
MeetMind Google Meet Bot
Autonomous browser bot using Playwright to:
- Join Google Meet meetings automatically
- Handle waiting rooms
- Capture audio stream via system audio
- Monitor participants
- Detect meeting end
- Auto-leave when meeting ends
"""

import asyncio
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Optional, Callable
from datetime import datetime

import structlog
from playwright.async_api import async_playwright, Page, Browser, BrowserContext

from app.core.config import settings
from app.core.redis_client import publish_event

logger = structlog.get_logger()


class GoogleMeetBot:
    """
    Autonomous bot that joins Google Meet sessions and captures audio.

    NOTE: This bot requires:
    1. A Google account with meeting access (injected via environment)
    2. System audio capture (via virtual audio device on Linux)
    3. FFmpeg for audio recording
    """

    BOT_NAME = "MeetMind Assistant"
    AUDIO_SAMPLE_RATE = 16000
    CHUNK_DURATION_SECONDS = 30  # Transcribe every 30s chunks

    def __init__(
        self,
        meeting_id: str,
        meeting_url: str,
        organization_id: str,
        audio_output_path: str,
        on_transcript_chunk: Optional[Callable] = None,
    ):
        self.meeting_id = meeting_id
        self.meeting_url = meeting_url
        self.organization_id = organization_id
        self.audio_output_path = audio_output_path
        self.on_transcript_chunk = on_transcript_chunk

        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.is_running = False
        self.is_in_meeting = False
        self.participants = []
        self.ffmpeg_process: Optional[subprocess.Popen] = None
        self.join_attempts = 0
        self.MAX_JOIN_ATTEMPTS = 3
        self.WAITING_ROOM_TIMEOUT = 300  # 5 minutes

    async def start(self):
        """Main entry point - launches bot and manages lifecycle."""
        logger.info("Starting Google Meet bot", meeting_id=self.meeting_id)
        await self._publish_status("joining")

        async with async_playwright() as playwright:
            try:
                await self._launch_browser(playwright)
                await self._navigate_to_meeting()
                await self._handle_pre_join()
                await self._join_meeting()
                await self._run_meeting_loop()
            except Exception as e:
                logger.error("Bot error", meeting_id=self.meeting_id, error=str(e))
                await self._publish_status("failed", error=str(e))
                raise
            finally:
                await self._cleanup()

    async def _launch_browser(self, playwright):
        """Launch Chromium with audio capture permissions."""
        self.browser = await playwright.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                "--allow-running-insecure-content",
                "--no-first-run",
                "--disable-extensions",
                "--disable-default-apps",
                "--autoplay-policy=no-user-gesture-required",
                "--window-size=1280,720",
                # Audio routing for capture
                "--alsa-output-device=pulse",
            ],
        )

        self.context = await self.browser.new_context(
            viewport={"width": 1280, "height": 720},
            permissions=["camera", "microphone"],
            # Use a persistent context to store Google auth
            # In production: inject saved auth state from secure storage
        )

        # Inject bot identity for Google Meet
        await self.context.add_init_script("""
            Object.defineProperty(navigator, 'mediaDevices', {
                value: {
                    getUserMedia: async (constraints) => {
                        return new MediaStream();
                    },
                    enumerateDevices: async () => []
                }
            });
        """)

        self.page = await self.context.new_page()

        # Suppress bot detection
        await self.page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            window.chrome = { runtime: {} };
        """)

    async def _navigate_to_meeting(self):
        """Navigate to meeting URL with Google auth handling."""
        logger.info("Navigating to meeting", url=self.meeting_url)

        # NOTE: Google OAuth is handled through saved browser state.
        # In production, inject pre-authenticated browser storage:
        # await self.context.add_cookies(get_google_cookies_for_bot())

        await self.page.goto(self.meeting_url, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(2)

        # Handle Google sign-in if redirected
        if "accounts.google.com" in self.page.url:
            logger.info("Google sign-in required - using bot credentials")
            # PLACEHOLDER: Inject Google bot account credentials
            # These should come from secure vault/environment
            # await self._perform_google_signin(BOT_EMAIL, BOT_PASSWORD)
            raise RuntimeError("Bot Google account not configured. Set BOT_GOOGLE_EMAIL/PASSWORD.")

    async def _handle_pre_join(self):
        """Handle the Meet pre-join screen - disable mic/camera, set name."""
        logger.info("Handling pre-join screen")

        # Wait for pre-join UI
        try:
            await self.page.wait_for_selector(
                '[data-prober="meet-prejoin-container"], [jsname="Qx7uuf"]',
                timeout=15000
            )
        except Exception:
            logger.warning("Pre-join screen not detected, proceeding")
            return

        # Set bot display name
        try:
            name_input = await self.page.query_selector('[jsname="YPqjbf"]')
            if name_input:
                await name_input.fill("")
                await name_input.type(self.BOT_NAME)
        except Exception:
            pass

        # Disable microphone
        try:
            mic_button = await self.page.query_selector('[data-prober="mic-button"], [aria-label*="microphone"]')
            if mic_button:
                mic_label = await mic_button.get_attribute("aria-label") or ""
                if "off" not in mic_label.lower():
                    await mic_button.click()
                    await asyncio.sleep(0.5)
        except Exception:
            pass

        # Disable camera
        try:
            cam_button = await self.page.query_selector('[data-prober="camera-button"], [aria-label*="camera"]')
            if cam_button:
                cam_label = await cam_button.get_attribute("aria-label") or ""
                if "off" not in cam_label.lower():
                    await cam_button.click()
                    await asyncio.sleep(0.5)
        except Exception:
            pass

    async def _join_meeting(self):
        """Click join button and handle waiting room."""
        logger.info("Attempting to join meeting")

        # Try join button selectors (Google Meet uses different selectors over time)
        join_selectors = [
            '[data-prober="join-button"]',
            '[jsname="Qx7uuf"] button',
            'button[jscontroller]:has-text("Join now")',
            'button:has-text("Join now")',
            'button:has-text("Ask to join")',
        ]

        for selector in join_selectors:
            try:
                btn = await self.page.query_selector(selector)
                if btn:
                    await btn.click()
                    logger.info("Clicked join button", selector=selector)
                    break
            except Exception:
                continue

        # Wait for meeting or waiting room
        await asyncio.sleep(3)
        await self._handle_waiting_room()

    async def _handle_waiting_room(self):
        """Poll until admitted or timeout."""
        logger.info("Checking for waiting room")
        deadline = time.time() + self.WAITING_ROOM_TIMEOUT

        while time.time() < deadline:
            # Check if we're in the meeting
            if await self._is_in_meeting():
                self.is_in_meeting = True
                logger.info("Successfully joined meeting", meeting_id=self.meeting_id)
                await self._publish_status("live")
                return

            # Check for waiting room message
            waiting = await self.page.query_selector('[data-prober="join-flow-waiting-screen"]')
            if waiting:
                logger.info("In waiting room, waiting for admission...")
                await asyncio.sleep(5)
                continue

            # Check for denied access
            denied = await self.page.query_selector('[jsname="rejected-message"]')
            if denied:
                raise RuntimeError("Meeting access denied")

            await asyncio.sleep(3)

        raise RuntimeError("Waiting room timeout - never admitted")

    async def _is_in_meeting(self) -> bool:
        """Detect if bot is currently in an active meeting."""
        indicators = [
            '[data-allocation-index]',  # participant grid
            '[data-call-ended="false"]',
            '[jsname="r4nke"]',  # meeting controls bar
        ]
        for sel in indicators:
            try:
                el = await self.page.query_selector(sel)
                if el:
                    return True
            except Exception:
                continue
        return False

    async def _run_meeting_loop(self):
        """Main meeting monitoring loop - capture audio and monitor state."""
        logger.info("Meeting loop started", meeting_id=self.meeting_id)
        self.is_running = True

        # Start audio recording
        await self._start_audio_capture()

        # Inject participant extraction script
        await self.page.expose_function("reportTranscript", self._handle_live_caption)

        # Enable Google Meet live captions if available
        await self._enable_captions()

        check_interval = 10  # seconds
        last_participant_check = 0

        while self.is_running:
            try:
                # Check if meeting ended
                if await self._meeting_ended():
                    logger.info("Meeting ended detected", meeting_id=self.meeting_id)
                    break

                now = time.time()

                # Periodic participant extraction
                if now - last_participant_check > 30:
                    await self._extract_participants()
                    last_participant_check = now

                await asyncio.sleep(check_interval)

            except Exception as e:
                logger.error("Meeting loop error", error=str(e))
                await asyncio.sleep(5)

        # Graceful exit
        await self._leave_meeting()

    async def _start_audio_capture(self):
        """
        Start FFmpeg audio capture from virtual audio device.
        On Linux with PulseAudio, the bot's audio plays through a virtual sink
        that FFmpeg can capture from.
        """
        os.makedirs(os.path.dirname(self.audio_output_path), exist_ok=True)

        # FFmpeg command to capture from PulseAudio virtual sink
        # In production: use a named virtual sink specific to this bot instance
        cmd = [
            "ffmpeg",
            "-f", "pulse",
            "-i", "default",          # REPLACE with virtual sink name for isolation
            "-acodec", "pcm_s16le",
            "-ar", str(self.AUDIO_SAMPLE_RATE),
            "-ac", "1",               # mono
            "-y",
            self.audio_output_path,
        ]

        try:
            self.ffmpeg_process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            logger.info("FFmpeg audio capture started", output=self.audio_output_path)
        except FileNotFoundError:
            logger.warning("FFmpeg not available - audio capture disabled")

    async def _enable_captions(self):
        """Try to enable Google Meet live captions for real-time text."""
        try:
            # Click more options -> captions
            more_btn = await self.page.query_selector('[aria-label*="More options"], [jsname="pRNPzb"]')
            if more_btn:
                await more_btn.click()
                await asyncio.sleep(1)
                captions_item = await self.page.query_selector('[jsname="captions"]')
                if captions_item:
                    await captions_item.click()
                    logger.info("Live captions enabled")
        except Exception:
            pass

    async def _handle_live_caption(self, caption_data: dict):
        """Called when a live caption is detected."""
        if self.on_transcript_chunk:
            await self.on_transcript_chunk({
                "meeting_id": self.meeting_id,
                "text": caption_data.get("text", ""),
                "speaker": caption_data.get("speaker", "Unknown"),
                "timestamp": time.time(),
                "is_final": caption_data.get("is_final", False),
            })

    async def _extract_participants(self):
        """Extract current participant list from Meet UI."""
        try:
            participant_elements = await self.page.query_selector_all('[data-participant-id]')
            participants = []
            for el in participant_elements:
                name_el = await el.query_selector('[jsname="PDpWxe"]')
                if name_el:
                    name = await name_el.inner_text()
                    participants.append(name.strip())
            self.participants = participants

            await publish_event(
                f"meeting:live:{self.meeting_id}",
                {
                    "type": "participants_update",
                    "meeting_id": self.meeting_id,
                    "participants": participants,
                    "timestamp": datetime.utcnow().isoformat(),
                }
            )
        except Exception as e:
            logger.warning("Participant extraction failed", error=str(e))

    async def _meeting_ended(self) -> bool:
        """Detect meeting end via UI indicators."""
        try:
            # Check for "call ended" screen
            end_indicators = [
                '[data-call-ended="true"]',
                '[jsname="call-ended-banner"]',
                'div:has-text("This call has ended")',
                'div:has-text("You left the call")',
            ]
            for sel in end_indicators:
                el = await self.page.query_selector(sel)
                if el:
                    return True

            # Check if page URL changed away from meet
            if "meet.google.com" not in self.page.url:
                return True

            return False
        except Exception:
            return True

    async def _leave_meeting(self):
        """Gracefully leave the meeting."""
        try:
            leave_selectors = [
                '[aria-label*="Leave call"]',
                '[jsname="CQylAd"]',
                'button[aria-label*="leave"]',
            ]
            for sel in leave_selectors:
                btn = await self.page.query_selector(sel)
                if btn:
                    await btn.click()
                    await asyncio.sleep(2)
                    break
        except Exception:
            pass

    async def _cleanup(self):
        """Clean up resources."""
        self.is_running = False

        if self.ffmpeg_process:
            self.ffmpeg_process.terminate()
            self.ffmpeg_process.wait()

        if self.page:
            try:
                await self.page.close()
            except Exception:
                pass

        if self.browser:
            try:
                await self.browser.close()
            except Exception:
                pass

        await self._publish_status("processing")
        logger.info("Bot cleanup complete", meeting_id=self.meeting_id)

    async def _publish_status(self, status: str, error: Optional[str] = None):
        """Publish meeting status update via Redis."""
        event = {
            "type": "meeting_status",
            "meeting_id": self.meeting_id,
            "status": status,
            "timestamp": datetime.utcnow().isoformat(),
        }
        if error:
            event["error"] = error
        await publish_event(f"meeting:live:{self.meeting_id}", event)
        await publish_event(f"org:events:{self.organization_id}", event)
