import wave
import struct
import requests

WAV_FILE = "my_voice.wav"
M1_URL = "http://127.0.0.1:8001/predict"

# Read WAV
with wave.open(WAV_FILE, "rb") as wav:
    channels = wav.getnchannels()
    sample_rate = wav.getframerate()
    sample_width = wav.getsampwidth()
    frames = wav.readframes(wav.getnframes())

print("Channels:", channels)
print("Sample rate:", sample_rate)
print("Sample width:", sample_width)

# This script expects 16-bit PCM WAV
if channels != 1:
    raise ValueError("WAV must be mono")

if sample_width != 2:
    raise ValueError("WAV must be 16-bit PCM")

# Convert PCM16 -> float [-1, 1]
samples = struct.unpack("<" + "h" * (len(frames) // 2), frames)
waveform = [x / 32768.0 for x in samples]

payload = {
    "waveform": waveform,
    "sample_rate": sample_rate,
    "chunk_id": "my-real-voice-test",
    "language": "English",
    "quality": "test",
    "timestamp": "2026-09-15T14:00:00"
}

response = requests.post(M1_URL, json=payload)

print("\nHTTP status:", response.status_code)
print("M1 response:")
print(response.text)