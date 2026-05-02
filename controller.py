import logging
import time
from typing import Optional

from hardware.buttons import ButtonEvent, ButtonEventType
from audio.recorder import AudioRecorder
from audio.stt import SpeechToText
from audio.tts import TextToSpeech
from ai.llm import LlmChat
from rag.retriever import RagRetriever
try:
    import RPi.GPIO as GPIO
except Exception:  # pragma: no cover - not on Pi
    GPIO = None

GREEN_LED_PIN = 23
RED_LED_PIN = 24

system_prompt = "Tu es rasspi, un assistant intelligent qui répond de manière concise et pertinente aux questions posées par l'utilisateur. Utilise un langage naturel et amical. Si tu ne connais pas la réponse, dis que tu ne sais pas au lieu de faire semblant de savoir. La réponse **doit être courte** Voici la question de l'utilisateur: "

class Controller:
    """
    Central coordinator.

    - All heavy work runs in the main thread via handle_event.
    - ButtonListener runs in its own thread and pushes ButtonEvent into a queue.
    """

    def __init__(
        self,
        event_queue,
    ) -> None:
        self.log = logging.getLogger("controller")
        self.event_queue = event_queue

        GPIO.setmode(GPIO.BCM)
        GPIO.setup(GREEN_LED_PIN, GPIO.OUT)
        GPIO.setup(RED_LED_PIN, GPIO.OUT)

        # Subsystems
        self.recorder = AudioRecorder()
        self.stt = SpeechToText()
        self.tts = TextToSpeech()
        self.llm = LlmChat()
        self.log.info("priming LLM...")
        self.llm.stream_chat("quelle est la capitale de la france?")

        # RAG subsystem (optional but preferred). If initialisation fails,
        # the assistant will still operate in plain LLM mode.
        self.rag: Optional[RagRetriever] = None
        try:
            self.rag = RagRetriever()
        except Exception:
            self.log.exception("Failed to initialise RAG. Falling back to plain LLM.")

        self._chat_recording = False
        GPIO.output(GREEN_LED_PIN, GPIO.HIGH)
        self.tts.speak("Bienvenue à l'édulab, je suis rasspi votre assistant intelligent, Appuyez et maintenez le bouton pour discuter avec moi.")

    # -------------------------------------------------
    # Event entry point
    # -------------------------------------------------
    def handle_event(self, event: ButtonEvent) -> None:
        try:
            if event.event_type == ButtonEventType.K1_LONG_CHAT_START:
                self._handle_chat_start()
            elif event.event_type == ButtonEventType.K1_LONG_CHAT_END:
                self._handle_chat_end()
        except Exception as e:
            self.log.exception("Error handling event %s: %s", event, e)
            self._return_to_idle()

    # -------------------------------------------------
    # Feature 3 – LLM chat (K1 hold >= 1s)
    # -------------------------------------------------
    def _handle_chat_start(self) -> None:
        self.log.info("Chat start (K1 hold detected).")
        try:            
            self.log.info(["Listening..."])
            GPIO.output(RED_LED_PIN, GPIO.HIGH)
            self.recorder.start()
            self._chat_recording = True
        except Exception:
            self.log.exception("Failed to start recording for chat.")
            self._chat_recording = False
            self._return_to_idle()

    def _handle_chat_end(self) -> None:
        self.log.info("Chat end (button released).")
        try:
            if not self._chat_recording:
                self.log.warning("Chat end received but recording was not active.")
                self._return_to_idle()
                return

            audio_path = None
            try:
                audio_path = self.recorder.stop()
            finally:
                self._chat_recording = False

            if not audio_path:
                self.log.error(["No audio"])
                return

            # STT
            
            self.log.info(["Transcribing..."])
            try:
                user_text = self.stt.transcribe(audio_path) or ""
            except Exception:
                self.log.exception("STT failed.")
                user_text = ""

            if not user_text.strip():
                self.log.warning(["Didn't hear", "anything."])
                try:
                    self.tts.speak("Je n'ai rien entendu")
                except Exception:
                    self.log.exception("TTS failed after empty STT.")
                time.sleep(1.5)
                return

            # LLM with optional RAG context (K1 only).
            self.log.info("User said: %s", user_text)
            self.log.info(["Thinking..."])

            context_chunks = []
            if self.rag is not None:
                try:
                    context_chunks = self.rag.retrieve_context(user_text, top_k=3)
                except Exception:
                    # Any failure here should not break the chat experience.
                    self.log.exception(
                        "RAG retrieval failed, falling back to normal LLM."
                    )
                    context_chunks = []

            full_response = ""
            try:
                user_text = system_prompt + user_text
                for token in self.llm.stream_chat(
                    user_text, context_chunks=context_chunks or None
                ):
                    full_response += token
                    self.log.info(full_response)                    
            except Exception:
                self.log.exception("LLM streaming failed.")

            if not full_response.strip():
                full_response = "I had a problem answering."

            try:
                self.tts.speak(full_response)
            except Exception:
                self.log.exception("TTS failed for LLM response.")

            # Persist this turn into the vector store so that future
            # retrieval can use conversational history as additional context.
            if self.rag is not None:
                try:
                    self.rag.add_conversation(user_text, full_response)
                except Exception:
                    self.log.exception("Failed to store conversation in RAG.")

        except Exception:
            self.log.exception("Chat flow failed.")
        finally:
            self._return_to_idle()

    # -------------------------------------------------
    # Helpers
    # -------------------------------------------------
    def _return_to_idle(self) -> None:
        GPIO.output(RED_LED_PIN, GPIO.LOW)
        return
