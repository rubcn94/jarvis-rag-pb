"""Test microphone recording with sounddevice."""
import sounddevice as sd
import numpy as np
import wave
from pathlib import Path

print("=" * 60)
print("Microphone Test")
print("=" * 60)

# List audio devices
print("\nAvailable audio devices:")
print(sd.query_devices())

# Get default input device
default_input = sd.query_devices(kind='input')
print(f"\nDefault input device: {default_input['name']}")
print(f"Sample rate: {default_input['default_samplerate']} Hz")
print(f"Channels: {default_input['max_input_channels']}")

# Record 3 seconds
print("\n" + "=" * 60)
print("Recording 3 seconds... SPEAK NOW!")
print("=" * 60)

duration = 3
sample_rate = 16000

recording = sd.rec(
    int(duration * sample_rate),
    samplerate=sample_rate,
    channels=1,
    dtype='int16'
)
sd.wait()

print("\nRecording finished!")

# Calculate volume (RMS)
rms = np.sqrt(np.mean(recording**2))
print(f"Audio RMS level: {rms:.2f}")

if rms < 100:
    print("⚠️  WARNING: Audio level very low! Check microphone volume.")
elif rms < 500:
    print("⚠️  Audio level low. Consider increasing microphone gain.")
else:
    print("✓ Audio level looks good!")

# Save to file
output_file = Path("test_recording.wav")
with wave.open(str(output_file), 'wb') as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)  # int16 = 2 bytes
    wf.setframerate(sample_rate)
    wf.writeframes(recording.tobytes())

print(f"\nSaved to: {output_file}")
print("Play this file to verify your microphone works.")
print("\nTo play: start test_recording.wav")
