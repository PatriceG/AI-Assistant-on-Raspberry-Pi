# AI-Assistant-on-Raspberry-Pi

**This assistant is heavily based on an [Multimodal AI Assistant for Raspberry Pi 5 by Suhas S Telkar](https://github.com/Chappie02/Multi-Modal-AI-Assistant-on-Raspberry-Pi-5)**

It was simplified in order to run on a RPi4 with 4GB of Ram and improve the TTS engine (I replaced espeak by Piper).

I replaced llama.cpp by API calls to Ollama running locally.

**Speech-To-Text + Local LLM + RAG Memory + Text-To-Speech**

**Fully Offline | Raspberry Pi 4 or 5 | Hardware-Controlled | Edge AI System**

This system runs without any cloud APIs, external servers, or terminal interaction. Everything operates locally on-device.

---

## Table of Contents

- [System Architecture](#system-architecture)
- [Hardware Requirements](#hardware-requirements)
- [Hardware Wiring](#hardware-wiring)
    - [Buttons (K1)](#push-buttons-k1)
- [Project Structure](#project-structure)
- [Installation](#installation)
  - [1. System Dependencies](#1-system-dependencies)
  - [2. Virtual Environment Setup](#2-virtual-environment-setup)
  - [3. Python Requirements](#3-python-requirements)
  - [4. Model Downloads](#4-model-downloads)
  - [5. Hardware Interface Configuration](#5-hardware-interface-configuration)
- [Usage](#usage)
- [License](#license)

---

## System Architecture

```
+-----------------------------------------------------------------------+
|                        RASPBERRY PI 4 or 5 (4GB)                           |
|                                                                       |
|  +---------------------+    +--------------------------------------+  |
|  |   HARDWARE LAYER    |    |           SOFTWARE LAYER             |  |
|  |                     |    |                                      |  |
|  |  [K1] GPIO 17 ------+--->|  ButtonListener (polling, 10ms)      |  |
|  |                     |    |  EventQueue (thread-safe)            |  |
|  |  USB Microphone ----+--->|       |                              |  |
|  |  Speaker     <------+----|       v                              |  |
|  |                     |    |  Controller (main thread)            |  |
|  |                     |    |   |                  |               |  |
|  |                     |    |   v                  v               |  |
|  |                     |    |  LLM              AudioRecorder      |  |
|  |                     |    |  (llama           (sounddevice)      |  |
|  |                     |    |   .cpp)             |                |  |
|  +---------------------+    |   |                 v                |  |
|                             |   |              STT (Vosk)          |  |
|                             |   |                 |                |  |
|                             |   v                 v                |  |
|                             |  TTS (Piper) <-- response            |  |
|                             |                                      |  |
|                             |  RAG Memory                          |  |
|                             |   ChromaDB + sentence-transformers   |  |
|                             |   (all-MiniLM-L6-v2)                 |  |
|                             +--------------------------------------+  |
|                                                                       |
| +------------------------------------------------------------------+  |
| | THREADING MODEL                                                  |  |
| |  Thread 1: main        --> Controller.handle_event() loop        |  |
| |                                                                  |  |
| |                                                                  |  |
| +------------------------------------------------------------------+  |
+-----------------------------------------------------------------------+
```

---

## Hardware Requirements

| Component               | Specification                          |
|-------------------------|----------------------------------------|
| Single-Board Computer   | Raspberry Pi 4 or 5 (4GB recommended)  |
| Operating System        | Raspberry Pi OS 64-bit (Bookworm)      |
| Microphone              | USB microphone                         |
| Speaker                 | speaker (wired, USB or Bluetooth, but bluetooth on RPi may be hard to steup)      |

---

## Hardware Wiring

### Push Button (K1)

The button uses BCM-numbered GPIO pins configured with internal pull-up resistors and connects its GPIO pin to GND when pressed (active-low logic).

| Button | Function         | GPIO (BCM) | Board Pin |
|--------|------------------|------------|-----------|
| K1     | Push-to-Talk     | GPIO 17    | Pin 11    |

---

## Button Controls

| Button | Action     | Behavior                                        |
|--------|------------|-------------------------------------------------|
| K1     | Hold >= 0.75s | Push-to-talk. Hold to record, release to submit |

Interactions are event-driven. The `ButtonListener` thread polls GPIO at 10ms intervals and pushes `ButtonEvent` objects into a thread-safe queue consumed by the `Controller` on the main thread.

---

## Operating Mode

1. User holds **K1** for at least 0.75 second to activate push-to-talk.
2. Audio is recorded via USB microphone using `sounddevice` (44.1kHz, mono).
3. On release, the audio buffer is written to a temporary WAV file.
4. **Vosk** performs offline speech-to-text transcription.
5. The transcribed text is sent to the **RAG retriever**, which queries ChromaDB for the top-3 most relevant context chunks (knowledge base entries and past conversations).
6. The augmented prompt (system + context + user query) is passed to a locally running Ollama.
8. After generation completes, the full response is spoken aloud via **Piper**.
9. The question-answer pair is persisted into the RAG vector store for future retrieval.

If RAG initialization or retrieval fails at any point, the system falls back to plain LLM inference without interrupting the user experience.

---

## Project Structure

```
assistant/
|-- main.py                     # Application entry point; thread orchestration
|-- controller.py               # Central event handler and subsystem coordinator
|-- requirements.txt            # Python package dependencies
|
|-- ai/
|   |-- llm.py                  # LLM inference via llama-cpp-python (Gemma GGUF)
|
|-- audio/
|   |-- recorder.py             # Push-to-talk audio recording (sounddevice)
|   |-- stt.py                  # Offline speech-to-text (Vosk)
|   |-- tts.py                  # Offline text-to-speech (Piper)
|
|-- hardware/
|   |-- buttons.py              # GPIO button listener with debounce logic
|
|-- rag/
|   |-- __init__.py
|   |-- embedder.py             # Sentence embedding (all-MiniLM-L6-v2)
|   |-- vector_store.py         # ChromaDB persistent vector store wrapper
|   |-- retriever.py            # RAG orchestration: indexing, retrieval, memory
|
|-- scripts/
|   |-- download_models.py      # Automated model downloader (LLM, YOLO, Vosk)
|
|-- data/
|   |-- knowledge_base/         # Plain text files for RAG indexing (.txt)
|
|-- models/                     # (created at runtime)|   
|   |-- piper/
|
```

---

## Installation

All steps below assume a fresh Raspberry Pi OS 64-bit (Bookworm) installation on a Raspberry Pi 4 or 5.

### 1. System Dependencies

These must be installed **before** creating the virtual environment or installing Python packages. Several Python libraries depend on system-level C libraries and tools.

```bash
sudo apt update && sudo apt upgrade -y

sudo apt install -y \
    python3-dev \
    python3-venv \
    python3-pip \
    libportaudio2 \
    portaudio19-dev \
    zlib1g-dev \
    libfreetype6-dev \
    git \
    build-essential

#install ollama
curl -fsSL https://ollama.com/install.sh | sh

#you may want to preload the model and try-out ollama on the shell. 
#if so do:
ollama run gemma3:1b

```

```bash
cd ~/AI-Assistant-on-Raspberry-Pi

python3 -m venv venv --system-site-packages
source venv/bin/activate
```

> **Note:** The `--system-site-packages` flag is required to inherit system-installed packages that are not available via pip.

### 3. Python Requirements

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

**`requirements.txt` contents:**

| Package                          | Purpose                                   |
|----------------------------------|-------------------------------------------|
| `sounddevice`                    | USB microphone audio capture              |
| `numpy`                          | Numerical operations                      |
| `Pillow`                         | Image processing and OLED rendering       |
| `RPi.GPIO`                       | GPIO pin access                           |
| `rpi-lgpio`                      | GPIO compatibility layer for Pi 5         |
| `gpiozero`                       | High-level and easy GPÏO access           |
| `openai`                         | Easily call openai-compatible LLM endpoints|
| `vosk`                           | Offline speech-to-text                    |
| `chromadb`                       | Persistent vector database for RAG        |
| `sentence-transformers`          | Text embeddings (all-MiniLM-L6-v2)        |
| `piper-tts`                      | High quality Text To Speech engine        |

> **Important:** `llama-cpp-python` compiles from source on ARM64. Expect the initial installation to take 10-15 minutes on a Raspberry Pi 5.

### 4. Model Downloads

The project includes an automated download script. Run it from within the activated virtual environment:

```bash
python scripts/download_models.py
```

This downloads three models into the `models/` directory:

| Model                            | File                             | Size   | Source                    |
|----------------------------------|----------------------------------|--------|---------------------------|
| Gemma 3 4B Instruct (IQ4_XS)    | `gemma-3-4b-it-IQ4_XS.gguf`     | ~2.3GB | Hugging Face (unsloth)    |
| YOLOv8 Nano                     | `yolo.pt`                        | ~6MB   | Ultralytics               |
| Vosk English (small)            | `vosk/` (extracted directory)    | ~40MB  | alphacephei.com           |

**To use a custom YOLO model** (e.g., a fine-tuned `best.pt`):

```bash
cp /path/to/your/best.pt models/yolo.pt
```

The `VisionSystem` class loads from `models/yolo.pt` by default.

The **sentence-transformers** embedding model (`all-MiniLM-L6-v2`) is downloaded automatically on first application launch via the `sentence_transformers` library.

### 5. Hardware Interface Configuration

Ensure I2C are enabled via `raspi-config`:

```bash
sudo raspi-config
```

Navigate to **Interface Options** and enable:
- I2C
- Camera (Legacy) -- if using Camera Module v2

Reboot after making changes:

```bash
sudo reboot
```

---

## Usage

```bash
cd ~/Desktop/mark69/assistant
source venv/bin/activate
python main.py
```

The system starts three concurrent threads:

1. **Animation thread** -- renders the idle eye animation on the OLED.
2. **Button listener thread** -- polls GPIO pins for K1/K2/K3 events.
3. **Main thread** -- processes button events through the `Controller`.

No terminal interaction is required after launch. All feedback is delivered through the OLED display and USB speaker.

## Performance Notes

| Metric                           | Approximate Value                |
|----------------------------------|----------------------------------|
| Cold boot to idle animation      | 15-25 seconds                    |
| LLM first-token latency         | 3-8 seconds                      |
| LLM token generation rate       | 5-10 tokens/second               |
| YOLOv8 Nano inference (first)   | 30+ seconds (model loading)      |
| YOLOv8 Nano inference (cached)  | 1-3 seconds                      |
| Vosk STT transcription          | Near real-time                   |
| RAG embedding + retrieval       | 0.5-2 seconds                    |
| OLED refresh rate               | ~20 FPS (animation loop)         |

- The Gemma 3 4B IQ4_XS quantization is selected specifically for the Pi 5's 4GB memory constraint. Peak RAM usage during LLM inference may reach 3.2-3.5 GB.
- The `n_ctx=2048` context window and `max_tokens=256` limits are tuned to balance response quality against memory and latency on ARM64.
- The RAG vector store uses a rolling window of 100 conversation entries to prevent unbounded disk and memory growth.
- The embedding model (`all-MiniLM-L6-v2`) is loaded once as a singleton and retained in memory for the process lifetime.
- YOLOv8 Nano is the smallest variant in the YOLO family; larger models (e.g., YOLOv8s, YOLOv8m) will exceed practical inference time on the Pi 5.


## Demo
<p align="left">
  <img src="https://github.com/user-attachments/assets/2211b823-ea61-4bdd-9bb5-43c0f1450c62" width="500">
</p>
<p align="left">
  <img src="https://github.com/user-attachments/assets/913da2bd-7748-4fc3-b378-35c95680a539" width="500">
</p>
<p align="left">
  <img src="https://github.com/user-attachments/assets/e21d83fe-214d-446e-8455-0748ebc4b440" width="500">
</p>

## License

Released under MIT License

Copyright (c) 2026 Suhas S Telkar with changes by Patrice Godard

## Install Service

```bash
mkdir -p ~/.config/systemd/user
cp ~/AI-Assistant-on-Raspberry-Pi/ai-assistant.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now ai-assistant.service
loginctl enable-linger pat
```