import logging
import os
import tempfile
import wave
from typing import Optional

try:
    import sounddevice as sd
except Exception:  # pragma: no cover
    sd = None


class AudioRecorder:
    """
    Simple blocking recorder using sounddevice.

    For push-to-talk:
      - start(): begin recording into an in-memory buffer
      - stop(): write buffer to temp WAV file and return path
    """

    def __init__(self, samplerate: int = 44100, channels: int = 1) -> None:
        self.log = logging.getLogger("recorder")
        self.samplerate = samplerate
        self.channels = channels
        self._buffer = []
        self._stream = None
        self.device = self._resolve_input_device()

    def _resolve_input_device(self):
        if sd is None:
            return None

        configured = os.getenv("ASSISTANT_INPUT_DEVICE","1")
        if configured is None or not configured.strip():
            self._log_available_input_devices()
            return None

        configured = configured.strip()
        try:
            if configured.isdigit():
                device = int(configured)
                info = sd.query_devices(device, "input")
                self.log.info("Using configured input device %s: %s", device, info["name"])
                return device

            for index, info in enumerate(sd.query_devices()):
                if info.get("max_input_channels", 0) < 1:
                    continue
                if configured.lower() in info["name"].lower():
                    self.log.info(
                        "Using configured input device %s matched by name: %s",
                        index,
                        info["name"],
                    )
                    return index

            self.log.warning(
                "Configured input device %r was not found. Falling back to default input device.",
                configured,
            )
        except Exception:
            self.log.exception("Failed while resolving input device %r.", configured)

        self._log_available_input_devices()
        return None

    def _log_available_input_devices(self) -> None:
        if sd is None:
            return

        try:
            default_input, default_output = sd.default.device
            self.log.info(
                "sounddevice defaults: input=%s output=%s",
                default_input,
                default_output,
            )
            for index, info in enumerate(sd.query_devices()):
                if info.get("max_input_channels", 0) < 1:
                    continue
                self.log.info(
                    "Input device %s: %s (hostapi=%s, channels=%s, default_samplerate=%s)",
                    index,
                    info["name"],
                    info["hostapi"],
                    info["max_input_channels"],
                    info["default_samplerate"],
                )
        except Exception:
            self.log.exception("Failed to enumerate input devices.")

    def start(self) -> None:
        if sd is None:
            self.log.error("sounddevice not available, cannot record.")
            return
        try:
            self._buffer = []

            def callback(indata, frames, time_info, status):  # type: ignore[override]
                if status:
                    self.log.warning("Recorder status: %s", status)
                self._buffer.append(indata.copy())

            self._stream = sd.InputStream(
                samplerate=self.samplerate,
                channels=self.channels,
                device=self.device,
                callback=callback,
            )
            self._stream.start()
            self.log.info(
                "Recording started with samplerate=%s channels=%s device=%s",
                self.samplerate,
                self.channels,
                self.device if self.device is not None else "default",
            )
        except Exception:
            self.log.exception("Failed to start recording.")
            self._stream = None
            self._buffer = []

    def stop(self) -> Optional[str]:
        if sd is None:
            return None
        try:
            if self._stream is not None:
                self._stream.stop()
                self._stream.close()
        except Exception:
            self.log.exception("Failed to stop recording stream.")
        finally:
            self._stream = None

        try:
            if not self._buffer:
                return None

            import numpy as np

            data = np.concatenate(self._buffer, axis=0)

            tmp = tempfile.NamedTemporaryFile(
                suffix=".wav", delete=False, prefix="assistant_audio_"
            )
            with wave.open(tmp, "wb") as wf:
                wf.setnchannels(self.channels)
                wf.setsampwidth(2)  # 16-bit
                wf.setframerate(self.samplerate)
                wf.writeframes((data * 32767).astype("int16").tobytes())

            path = tmp.name
            self.log.info("Saved audio to %s", path)
            return path
        except Exception:
            self.log.exception("Failed to save recorded audio.")
            return None
