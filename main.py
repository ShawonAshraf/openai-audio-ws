import json
import base64
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
import websockets
from loguru import logger
from config import settings

app = FastAPI(title="Audio-to-Audio Chat")

# OpenAI Realtime API endpoint
OPENAI_REALTIME_URL = "wss://api.openai.com/v1/realtime?model=gpt-4o-realtime-preview-2024-10-01"


@app.get("/")
async def get():
    """Serve the audio chat HTML page"""
    with open("index.html", "r", encoding="utf-8") as f:
        html_content = f.read()
    return HTMLResponse(content=html_content)


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint that receives audio from client, sends to OpenAI, and streams back response
    """
    await websocket.accept()
    
    # Get API key from settings
    api_key = settings.openai_api_key.get_secret_value()
    
    # Headers for OpenAI connection
    headers = {
        "Authorization": f"Bearer {api_key}",
        "OpenAI-Beta": "realtime=v1"
    }
    
    try:
        # Send ready signal to client
        await websocket.send_json({"type": "ready"})
        
        while True:
            # Wait for audio data from client
            data = await websocket.receive()
            
            if "bytes" in data:
                audio_size = len(data["bytes"])
                logger.info(f"Received audio data from client: {audio_size} bytes, connecting to OpenAI...")
                
                if audio_size == 0:
                    logger.warning("Audio data is empty!")
                    await websocket.send_json({"type": "error", "message": "Audio data is empty"})
                    continue
                
                # Connect to OpenAI Realtime API
                async with websockets.connect(
                    OPENAI_REALTIME_URL,
                    additional_headers=headers
                ) as openai_ws:
                    
                    logger.success("Connected to OpenAI Realtime API")
                    
                    # Send initial session configuration
                    session_update = {
                        "type": "session.update",
                        "session": {
                            "modalities": ["text", "audio"],
                            "instructions": "You are a helpful AI assistant. Have a natural conversation with the user in English.",
                            "voice": "alloy",
                            "input_audio_format": "pcm16",
                            "output_audio_format": "pcm16",
                            "input_audio_transcription": {
                                "model": "whisper-1"
                            },
                            "turn_detection": None  # Disable server VAD, we handle it client-side
                        }
                    }
                    await openai_ws.send(json.dumps(session_update))
                    
                    # Send the audio data (base64 encoded)
                    audio_base64 = base64.b64encode(data["bytes"]).decode('utf-8')
                    logger.debug(f"Sending audio buffer: {len(audio_base64)} chars base64 ({len(data['bytes'])} bytes raw)")
                    audio_append = {
                        "type": "input_audio_buffer.append",
                        "audio": audio_base64
                    }
                    await openai_ws.send(json.dumps(audio_append))
                    
                    # Commit the audio buffer
                    commit = {
                        "type": "input_audio_buffer.commit"
                    }
                    logger.debug(f"Committing audio buffer: {commit}")
                    await openai_ws.send(json.dumps(commit))
                    
                    # Create a response
                    response_create = {
                        "type": "response.create",
                        "response": {
                            "modalities": ["text", "audio"]
                        }
                    }
                    await openai_ws.send(json.dumps(response_create))
                    
                    # Stream responses back to client
                    audio_chunks = []
                    transcript_chunks = []
                    
                    try:
                        while True:
                            message = await openai_ws.recv()
                            event = json.loads(message)
                            
                            logger.debug(f"Received event: {event.get('type')}")
                            
                            # Forward all events to client for transparency
                            await websocket.send_json(event)
                            
                            # Collect audio chunks
                            if event.get("type") == "response.audio.delta":
                                audio_chunks.append(event.get("delta", ""))
                            
                            # Collect transcript
                            if event.get("type") == "response.audio_transcript.delta":
                                transcript_chunks.append(event.get("delta", ""))
                            
                            # When response is done, signal completion
                            if event.get("type") == "response.done":
                                logger.info("Response complete")
                                await websocket.send_json({
                                    "type": "response_complete",
                                    "transcript": "".join(transcript_chunks)
                                })
                                break
                        
                        logger.info("Response complete")
                        logger.debug(f"Response transcript: {''.join(transcript_chunks)}")
                                
                    except websockets.exceptions.ConnectionClosed:
                        logger.warning("OpenAI connection closed")
                        await websocket.send_json({"type": "error", "message": "OpenAI connection closed"})
                    
            elif "text" in data:
                # Handle text messages if needed
                message = json.loads(data["text"])
                if message.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
                    
    except WebSocketDisconnect:
        logger.info("Client disconnected")
    except Exception:
        logger.error("WebSocket connection closed.")
        try:
            await websocket.send_json({"type": "error", "message": "WebSocket connection closed."})
        except Exception:
            logger.error("Error sending error message to client.")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

