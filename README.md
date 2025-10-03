# Audio-to-Audio Chat with OpenAI Realtime API

A FastAPI-based WebSocket server that enables real-time audio-to-audio conversations using OpenAI's Realtime API.

## Features

- Real-time audio streaming to OpenAI's GPT-4o Realtime API
- WebSocket-based bidirectional communication
- Support for both text and audio messages
- Server-side Voice Activity Detection (VAD)
- Simple web interface for testing

## Setup

1. Install dependencies using uv:
```bash
uv sync
```

2. Create a `.env` file in the project root with your OpenAI API key:
```
OPENAI_API_KEY=your_openai_api_key_here
```

## Running the Server

```bash
uv run python main.py
```

Or using uvicorn directly:
```bash
uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The server will start on `http://localhost:8000`

## Usage

### Web Interface

Visit `http://localhost:8000` in your browser to access the simple test interface.

### WebSocket Endpoint

Connect to `ws://localhost:8000/ws` to establish a WebSocket connection.

#### Message Format

**Text Messages:**
Send JSON messages directly to the OpenAI Realtime API:
```json
{
    "type": "conversation.item.create",
    "item": {
        "type": "message",
        "role": "user",
        "content": [
            {
                "type": "input_text",
                "text": "Hello, how are you?"
            }
        ]
    }
}
```

**Audio Messages:**
Send binary audio data (PCM16 format, 24kHz, mono). The server will automatically wrap it in the appropriate format for OpenAI.

#### Receiving Messages

All responses from OpenAI are forwarded as text (JSON) messages containing:
- Transcriptions of user audio
- AI responses (text and audio)
- Session events
- Error messages

## Architecture

The server acts as a relay between clients and the OpenAI Realtime API:

```
Client <--> FastAPI WebSocket <--> OpenAI Realtime API
         (ws://localhost:8000/ws)   (wss://api.openai.com/v1/realtime)
```

## Configuration

The session is configured with:
- **Modalities**: Text and Audio
- **Voice**: Alloy
- **Audio Format**: PCM16 (16-bit PCM, 24kHz, mono)
- **Turn Detection**: Server-side VAD with 500ms silence threshold
- **Transcription**: Whisper-1 model for input audio

You can modify these settings in `main.py` in the `session_update` configuration.

## API Reference

- `GET /` - Web interface for testing
- `WebSocket /ws` - Main WebSocket endpoint for audio/text communication

## Requirements

- Python 3.12+
- OpenAI API key with access to the Realtime API
- Dependencies managed via uv (see `pyproject.toml`)


