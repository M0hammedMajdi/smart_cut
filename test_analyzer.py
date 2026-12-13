
from pathlib import Path
from core.analyzer import analyze_silence

video = input("Enter video path: ").strip().strip('"').strip("'")

if not Path(video).is_file():
    print("ERROR: Video file not found!")
    raise SystemExit(1)

try:
    silences = analyze_silence(
        video,
        noise_db=-35,
        min_silence=1.0
    )

    print("\nDetected silences:\n")

    for silence in silences:
        print(silence)

    print(f"\nTotal silences: {len(silences)}")

except Exception as error:
    print(f"\nERROR: {error}")
