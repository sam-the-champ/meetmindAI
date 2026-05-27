"""
MeetMind Transcription Service
Uses faster-whisper for local transcription + OpenAI Whisper API as fallback.
Includes speaker diarization via speaker change detection.
"""

import os
import time
import asyncio
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

import structlog

logger = structlog.get_logger()


@dataclass
class TranscriptSegment:
    start: float
    end: float
    text: str
    speaker: str
    confidence: float


class TranscriptionService:
    """
    Transcription pipeline:
    1. Try faster-whisper (local, free, fast)
    2. Fall back to OpenAI Whisper API if local fails
    3. Post-process: speaker diarization, cleanup, timestamp alignment
    """

    SUPPORTED_LANGUAGES = ["en", "es", "fr", "de", "zh", "ja", "ko", "pt", "ar"]

    def __init__(self):
        self._local_model = None
        self._model_loaded = False
        self._openai_client = None

    def _load_local_model(self):
        """Lazily load faster-whisper model."""
        if self._model_loaded:
            return
        try:
            from faster_whisper import WhisperModel
            # Use "large-v3" for best accuracy, "base" for speed
            # In production: use "large-v3" on GPU
            model_size = os.environ.get("WHISPER_MODEL_SIZE", "base")
            device = "cuda" if self._has_gpu() else "cpu"
            compute_type = "float16" if device == "cuda" else "int8"

            logger.info("Loading Whisper model", size=model_size, device=device)
            self._local_model = WhisperModel(model_size, device=device, compute_type=compute_type)
            self._model_loaded = True
            logger.info("Whisper model loaded successfully")
        except Exception as e:
            logger.warning("Failed to load local Whisper model", error=str(e))

    def _has_gpu(self) -> bool:
        try:
            import torch
            return torch.cuda.is_available()
        except ImportError:
            return False

    async def transcribe_file(
        self,
        audio_path: str,
        language: str = "en",
        speaker_count: Optional[int] = None,
    ) -> List[TranscriptSegment]:
        """
        Transcribe an audio file and return timestamped segments with speakers.
        """
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        file_size_mb = os.path.getsize(audio_path) / (1024 * 1024)
        logger.info("Transcribing audio", path=audio_path, size_mb=round(file_size_mb, 2))

        # Try local model first
        segments = await self._transcribe_local(audio_path, language)

        if not segments:
            # Fallback to OpenAI API
            logger.info("Local transcription failed, using OpenAI API")
            segments = await self._transcribe_openai_api(audio_path, language)

        # Apply speaker diarization
        segments = await self._apply_speaker_labels(segments, speaker_count)

        logger.info("Transcription complete", segment_count=len(segments))
        return segments

    async def _transcribe_local(self, audio_path: str, language: str) -> List[TranscriptSegment]:
        """Run faster-whisper locally in thread pool."""
        try:
            self._load_local_model()
            if not self._local_model:
                return []

            loop = asyncio.get_event_loop()
            segments = await loop.run_in_executor(
                None,
                self._run_whisper_sync,
                audio_path,
                language,
            )
            return segments
        except Exception as e:
            logger.error("Local transcription error", error=str(e))
            return []

    def _run_whisper_sync(self, audio_path: str, language: str) -> List[TranscriptSegment]:
        """Synchronous faster-whisper transcription (runs in thread pool)."""
        segments_iter, info = self._local_model.transcribe(
            audio_path,
            language=language,
            beam_size=5,
            word_timestamps=True,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 500},
        )

        result = []
        for seg in segments_iter:
            result.append(TranscriptSegment(
                start=seg.start,
                end=seg.end,
                text=seg.text.strip(),
                speaker="Unknown",
                confidence=seg.avg_logprob,
            ))
        return result

    async def _transcribe_openai_api(self, audio_path: str, language: str) -> List[TranscriptSegment]:
        """
        Fallback: OpenAI Whisper API transcription with timestamps.
        REQUIRES: OPENAI_API_KEY in environment.
        """
        try:
            from openai import AsyncOpenAI
            from app.core.config import settings

            client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

            with open(audio_path, "rb") as audio_file:
                response = await client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                    response_format="verbose_json",
                    timestamp_granularities=["segment"],
                    language=language,
                )

            segments = []
            for seg in (response.segments or []):
                segments.append(TranscriptSegment(
                    start=seg.start,
                    end=seg.end,
                    text=seg.text.strip(),
                    speaker="Unknown",
                    confidence=seg.avg_logprob if hasattr(seg, 'avg_logprob') else 0.9,
                ))
            return segments

        except Exception as e:
            logger.error("OpenAI transcription error", error=str(e))
            return []

    async def _apply_speaker_labels(
        self,
        segments: List[TranscriptSegment],
        speaker_count: Optional[int],
    ) -> List[TranscriptSegment]:
        """
        Apply speaker diarization via change detection.

        In production, integrate with:
        - pyannote.audio for real diarization
        - Or AWS Transcribe with speaker separation
        - Or AssemblyAI diarization API

        For MVP: use silence-based speaker change detection.
        """
        if not segments:
            return segments

        # Simple speaker change detection via gap analysis
        current_speaker = 1
        speaker_map = {}
        labeled = []

        for i, seg in enumerate(segments):
            if i == 0:
                seg.speaker = f"Speaker {current_speaker}"
                labeled.append(seg)
                continue

            prev = segments[i - 1]
            gap = seg.start - prev.end

            # If gap > 2 seconds, likely speaker change
            if gap > 2.0 and (not speaker_count or current_speaker < speaker_count):
                current_speaker += 1

            seg.speaker = f"Speaker {current_speaker}"
            labeled.append(seg)

        return labeled

    async def transcribe_chunk_realtime(
        self,
        audio_chunk: bytes,
        sample_rate: int = 16000,
    ) -> Optional[str]:
        """
        Transcribe a small audio chunk for real-time processing.
        Used during live meetings for streaming captions.
        """
        try:
            import tempfile
            import wave

            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                with wave.open(tmp.name, 'w') as wav_file:
                    wav_file.setnchannels(1)
                    wav_file.setsampwidth(2)  # 16-bit
                    wav_file.setframerate(sample_rate)
                    wav_file.writeframes(audio_chunk)
                tmp_path = tmp.name

            segments = await self.transcribe_file(tmp_path, language="en")
            os.unlink(tmp_path)

            return " ".join(s.text for s in segments) if segments else None

        except Exception as e:
            logger.error("Real-time chunk transcription error", error=str(e))
            return None


# Singleton
transcription_service = TranscriptionService()
