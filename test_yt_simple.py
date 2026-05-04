"""Simple test for YouTube transcript API."""

from youtube_transcript_api import YouTubeTranscriptApi

video_id = "bTTxoXzSzvI"

print(f"Video ID: {video_id}")
print("="*60)

try:
    # Method from working code
    api = YouTubeTranscriptApi()
    transcript_list = api.list(video_id)

    print("Available transcripts:")

    # Try Spanish auto-generated
    try:
        transcript = transcript_list.find_generated_transcript(['es', 'es-ES', 'es-MX'])
        print(f"FOUND Spanish auto-generated: {transcript.language_code}")
        data = transcript.fetch()
        print(f"Lines: {len(data)}")
        print(f"First line: {data[0]['text'][:100]}")
    except Exception as e:
        print(f"No Spanish auto-generated: {e}")

    # Try Spanish manual
    try:
        transcript = transcript_list.find_manually_created_transcript(['es', 'es-ES'])
        print(f"FOUND Spanish manual: {transcript.language_code}")
        data = transcript.fetch()
        print(f"Lines: {len(data)}")
    except Exception as e:
        print(f"No Spanish manual: {e}")

    # Try English auto-generated
    try:
        transcript = transcript_list.find_generated_transcript(['en', 'en-US'])
        print(f"FOUND English auto-generated: {transcript.language_code}")
        data = transcript.fetch()
        print(f"Lines: {len(data)}")
        print(f"First line: {data[0]['text'][:100]}")
    except Exception as e:
        print(f"No English auto-generated: {e}")

    # Try English manual
    try:
        transcript = transcript_list.find_manually_created_transcript(['en', 'en-US'])
        print(f"FOUND English manual: {transcript.language_code}")
        data = transcript.fetch()
        print(f"Lines: {len(data)}")
    except Exception as e:
        print(f"No English manual: {e}")

except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()
