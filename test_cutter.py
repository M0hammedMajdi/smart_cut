
from core.analyzer import analyze_silence
from core.cutter import cut_video

video = input("Video path: ").strip().strip('"')

print("Analyzing video...")

silences = analyze_silence(
    video,
    noise_db=-35,
    min_silence=1.0
)

print(f"Found {len(silences)} silences.")

print("Creating new video...")

output = cut_video(video, silences)

print(f"Done! Output: {output}")

