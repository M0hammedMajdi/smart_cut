
from pathlib import Path

from core.analyzer import analyze_silence
from core.timeline import build_timeline
from core.zoom_engine import build_zoom_plan
from core.cutter import cut_video
from core.zoom_renderer import apply_zoom_effects
from utils.ffmpeg import get_video_info


VIDEO = Path(
    r"C:\Users\moham\Smart-Silence-Cutter\INPUT\1101.mp4"
)

PADDING = 0.5


def main():
    print("\n[1/4] Analyzing video...")

    silences = analyze_silence(VIDEO)

    print(f"Detected silences: {len(silences)}")

    print("\n[2/4] Building timeline...")

    video_duration = get_video_info(str(VIDEO))

    timeline = build_timeline(
        video_duration,
        silences,
        padding=PADDING,
    )

    print(f"Original duration: {video_duration:.2f}s")
    print(f"Final duration: {timeline['total_duration']:.2f}s")
    print(f"Transitions: {len(timeline['transitions'])}")

    if not timeline["transitions"]:
        print("No transitions found. Nothing to zoom.")
        return

    zoom_plan = build_zoom_plan(
        timeline,
        strength=1.3,
        animation_speed="medium",
    )
    print("\nZOOM PLAN:")
    print("Number of zoom effects:", len(zoom_plan))

    for i, item in enumerate(zoom_plan):
        print(
            i + 1,
            "time:", item["time"],
            "effect:", item["effect"],
            "strength:", item["strength"]
        )

    print("\n[3/4] Cutting silent sections...")

    cut_path = cut_video(
        VIDEO,
        silences,
        padding=PADDING,
    )

    print(f"Cut video: {cut_path}")

    print("\n[4/4] Applying smart zoom...")

    final_path = apply_zoom_effects(
        cut_path,
        zoom_plan,
    )

    print("\nSUCCESS!")
    print(f"Final video: {final_path}")


if __name__ == "__main__":
    main()
