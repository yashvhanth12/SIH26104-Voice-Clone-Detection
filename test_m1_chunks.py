import wave
import struct
import statistics
import requests

WAV_FILE = "my_voice.wav"
M1_URL = "http://127.0.0.1:8001/predict"

CHUNK_SECONDS = 2.0
HOP_SECONDS = 1.0
SAMPLE_RATE_REQUIRED = 16000

def read_pcm16_mono_wav(path):
    with wave.open(path, "rb") as wav:
        channels = wav.getnchannels()
        sample_rate = wav.getframerate()
        sample_width = wav.getsampwidth()
        frames = wav.readframes(wav.getnframes())

    if channels != 1:
        raise ValueError(f"Expected mono WAV, got {channels} channels")
    if sample_width != 2:
        raise ValueError(f"Expected 16-bit PCM WAV, got sample width {sample_width}")
    if sample_rate != SAMPLE_RATE_REQUIRED:
        raise ValueError(
            f"Expected {SAMPLE_RATE_REQUIRED} Hz WAV, got {sample_rate} Hz"
        )

    samples = struct.unpack("<" + "h" * (len(frames) // 2), frames)
    return [x / 32768.0 for x in samples], sample_rate

def main():
    waveform, sample_rate = read_pcm16_mono_wav(WAV_FILE)

    chunk_size = int(CHUNK_SECONDS * sample_rate)
    hop_size = int(HOP_SECONDS * sample_rate)

    print("M1 2-SECOND CHUNK TEST")
    print("=" * 70)
    print(f"File: {WAV_FILE}")
    print(f"Sample rate: {sample_rate} Hz")
    print(f"Total duration: {len(waveform) / sample_rate:.2f} s")
    print(f"Chunk: {CHUNK_SECONDS:.1f} s")
    print(f"Hop: {HOP_SECONDS:.1f} s")
    print()

    probabilities = []
    results = []

    start = 0
    chunk_number = 1

    while start < len(waveform):
        end = min(start + chunk_size, len(waveform))
        chunk = waveform[start:end]
        duration = len(chunk) / sample_rate

        # M1 requires at least 0.5 seconds.
        if duration < 0.5:
            break

        # Simple RMS to identify very quiet chunks.
        rms = (sum(x * x for x in chunk) / len(chunk)) ** 0.5

        payload = {
            "waveform": chunk,
            "sample_rate": sample_rate,
            "chunk_id": f"real-voice-chunk-{chunk_number:03d}",
            "language": "English",
            "quality": "test",
            "timestamp": "2026-09-15T00:00:00",
        }

        try:
            response = requests.post(M1_URL, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()

            p = float(data["synthetic_probability"])
            label = data["label_name"]
            threshold = float(data["threshold"])

            probabilities.append(p)
            results.append(data)

            print(
                f"Chunk {chunk_number:02d} | "
                f"{start/sample_rate:5.1f}-{end/sample_rate:5.1f}s | "
                f"RMS={rms:.4f} | "
                f"P(AI)={p:.6f} | "
                f"{label}"
            )

        except Exception as exc:
            print(f"Chunk {chunk_number:02d} | ERROR: {exc}")

        chunk_number += 1
        start += hop_size

    print()
    print("=" * 70)

    if not probabilities:
        print("No successful M1 predictions were received.")
        return

    print(f"Chunks tested: {len(probabilities)}")
    print(f"Mean P(AI):   {statistics.mean(probabilities):.6f}")
    print(f"Median P(AI): {statistics.median(probabilities):.6f}")
    print(f"Min P(AI):    {min(probabilities):.6f}")
    print(f"Max P(AI):    {max(probabilities):.6f}")
    print(f"Threshold:    {threshold:.6f}")

    real_count = sum(p < threshold for p in probabilities)
    ai_count = sum(p >= threshold for p in probabilities)

    print()
    print(f"Chunks classified REAL:         {real_count}")
    print(f"Chunks classified AI_GENERATED: {ai_count}")

    print()
    print("INTERPRETATION")
    print("-" * 70)

    if ai_count == len(probabilities):
        print(
            "All chunks are classified as AI_GENERATED. "
            "This strongly indicates an M1 model/feature-domain problem "
            "rather than a single bad chunk."
        )
    elif ai_count == 0:
        print(
            "All chunks are classified REAL. "
            "The whole-recording false positive may be caused by "
            "how the long recording was represented."
        )
    else:
        print(
            "The result is mixed. Some chunks are REAL and some are "
            "AI_GENERATED. We should inspect the chunk-level probabilities "
            "and audio conditions before changing the model."
        )

if __name__ == "__main__":
    main()
