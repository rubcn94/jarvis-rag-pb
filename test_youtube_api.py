"""Test YouTube Transcript API to see available languages."""

from youtube_transcript_api import YouTubeTranscriptApi
import sys

if len(sys.argv) < 2:
    print("Usage: python test_youtube_api.py <video_url>")
    print("Example: python test_youtube_api.py https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    sys.exit(1)

url = sys.argv[1]

# Extract video ID
import re
patterns = [
    r'(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/|m\.youtube\.com\/watch\?v=)([a-zA-Z0-9_-]{11})',
]

video_id = None
for pattern in patterns:
    match = re.search(pattern, url)
    if match:
        video_id = match.group(1)
        break

if not video_id:
    print(f"❌ Invalid YouTube URL: {url}")
    sys.exit(1)

print(f"Video ID: {video_id}")
print("\n" + "="*60)
print("AVAILABLE TRANSCRIPTS:")
print("="*60 + "\n")

try:
    # Method 1: Try get_transcripts_list (newer API)
    try:
        transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
        print("✅ Using list_transcripts() method\n")

        for transcript in transcript_list:
            print(f"Language: {transcript.language}")
            print(f"  Code: {transcript.language_code}")
            print(f"  Auto-generated: {transcript.is_generated}")
            print(f"  Translatable: {transcript.is_translatable}")
            print()
    except AttributeError:
        # Method 2: Use older API
        print("⚠️ list_transcripts() not available, trying get_transcript()\n")

        # Try common languages
        for lang in ['es', 'en', 'es-ES', 'es-MX', 'en-US', 'en-GB']:
            try:
                transcript = YouTubeTranscriptApi.get_transcript(video_id, languages=[lang])
                print(f"✅ Found transcript in: {lang}")
                print(f"   Entries: {len(transcript)}")
                print(f"   First line: {transcript[0]['text'][:50]}...")
                print()
            except Exception as e:
                print(f"❌ No transcript in {lang}: {type(e).__name__}")

except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "="*60)
print("TESTING SPANISH DOWNLOAD:")
print("="*60 + "\n")

try:
    # Try Spanish (any variant)
    for lang_code in ['es', 'es-ES', 'es-MX', 'es-419']:
        try:
            transcript = YouTubeTranscriptApi.get_transcript(video_id, languages=[lang_code])
            print(f"✅ SUCCESS with language code: {lang_code}")
            print(f"   Total entries: {len(transcript)}")
            print(f"   First 3 lines:")
            for i, entry in enumerate(transcript[:3]):
                print(f"     {i+1}. {entry['text']}")
            break
        except Exception as e:
            print(f"❌ Failed with {lang_code}: {type(e).__name__}: {e}")
    else:
        print("\n⚠️ No Spanish transcript found in any variant")
        print("Try downloading in English or another language")

except Exception as e:
    print(f"❌ Error during Spanish test: {e}")
