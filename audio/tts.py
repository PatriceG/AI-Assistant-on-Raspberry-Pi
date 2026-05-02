import logging
from piper import PiperVoice, SynthesisConfig
from pathlib import Path
import sounddevice as sd
import numpy as np

script_dir = Path(__file__).parent.resolve()


class TextToSpeech:
    """
    
    """

    def __init__(self, voice: str = "fr") -> None:
        self.log = logging.getLogger("tts")
        self.voice = voice
        self.synthesis_config = SynthesisConfig(
        volume=1,  # half as loud
        length_scale=0.95,
        noise_scale=0.7,  # more audio variation
        noise_w_scale=0.7,  # more speaking variation
        normalize_audio=True, # use raw audio from voice
        )
        self.voice =PiperVoice.load(script_dir.parent / "models" / "piper" / "fr_FR-upmc-medium.onnx")
        self.stream = sd.OutputStream(self.voice.config.sample_rate, channels=1, dtype='int16')
        self.stream.start()



    def speak(self, text: str) -> None:
        if not text:
            return
        try:
             
            for chunk in self.voice.synthesize(text, self.synthesis_config):
                self.stream.write(chunk.audio_int16_array)

        except Exception:
            self.log.exception("TTS failed for text: %s", text)

    def close(self) -> None:
        self.stream.stop()
        self.stream.close() 