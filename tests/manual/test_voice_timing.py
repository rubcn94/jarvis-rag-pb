"""Test voice daemon timing - Shows when to speak wake word vs command.

This script helps understand the timing:
1. Say "jarvis" ONLY
2. WAIT for beep/response ("Sí?")
3. THEN say command: "abre youtube"

The daemon needs ~1 second to switch modes.
"""
import time

print("=" * 60)
print("VOICE TIMING TEST")
print("=" * 60)
print()
print("CORRECT USAGE:")
print("  1. Say: 'jarvis'")
print("     [WAIT for beep or 'Sí?']")
print("  2. Say: 'abre youtube'")
print()
print("WRONG USAGE (what you're doing now):")
print("  ❌ Say: 'jarvis abre youtube' (all at once)")
print()
print("=" * 60)
print()

# Simulate the daemon flow
print("Simulating daemon flow:")
print()

print("[1] 🎤 Listening for wake word...")
time.sleep(1)
input("    👉 Say 'jarvis' and press ENTER to simulate")

print("[2] ✅ Wake word detected!")
print("    🔔 Playing beep: 'Sí?'")
print("    🎤 Now recording command (5 seconds)...")
time.sleep(1)

input("    👉 Say 'abre youtube' and press ENTER to simulate")

print("[3] ✅ Command recorded!")
print("    📝 Transcribing: 'abre youtube'")
print("    ⚙️  Executing command...")
print()

print("=" * 60)
print("KEY POINT:")
print("=" * 60)
print("You MUST pause between 'jarvis' and your command")
print("The daemon needs ~1 second to switch from wake word")
print("detection mode to command recording mode")
print()
print("If you say 'jarvis abre youtube' continuously:")
print("  - Wake word detector hears: 'jarvis abre youtube'")
print("  - Switches to recording mode")
print("  - Records: [silence] (you already said the command!)")
print("  - Result: Empty transcription")
print("=" * 60)
