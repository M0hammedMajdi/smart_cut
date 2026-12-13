
import json
import subprocess
from pathlib import Path
from fractions import Fraction

from utils.ffmpeg import get_ffmpeg, get_ffprobe
from core.zoom_filters import build_zoom_filter


VIDEO = Path(
    r"C:\Users\moham\Smart-Silence-Cutter\INPUT\1101.mp4"
)

OUTPUT_DIR = Path("output/zoom_tests")

EFFECTS = [
    "quick_zoom_in",
    "smooth_zoom_in",
    "quick_zoom_out",
    "smooth_zoom_out",
    "punch_zoom",
    "dynamic_zoom",
]


def get_video_details(video_path):
    command = [
        get_ffprobe(),
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries",
        "stream=width,height,avg_frame_rate,r_frame_rate",
        "-of", "json",
        str(video_path),
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )

    data = json.loads(result.stdout)
    stream = data["streams"][0]

    width = int(stream["width"])
    height = int(stream["height"])

    rate = stream.get("avg_frame_rate", "0/0")

    if rate == "0/0":
        rate = stream.get("r_frame_rate", "30/1")

    fps = float(Fraction(rate))

    if not math_is_valid_fps(fps):
        fps = 30.0

    return width, height, fps


def math_is_valid_fps(value):
    return value > 0 and value < 241


def main():
    if not VIDEO.exists():
        raise FileNotFoundError(f"Video not found: {VIDEO}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    width, height, fps = get_video_details(VIDEO)

    print("\nVIDEO INFORMATION")
    print(f"Resolution: {width}x{height}")
    print(f"FPS: {fps:.3f}")

    for effect in EFFECTS:
        print("\n" + "=" * 50)
        print(f"Rendering: {effect}")

        video_filter = build_zoom_filter(
            effect=effect,
            strength=1.3,
            animation_speed="medium",
            fps=fps,
            width=width,
            height=height,
        )

        output_path = OUTPUT_DIR / f"{effect}.mp4"

        command = [
            get_ffmpeg(),
            "-y",
            "-i", str(VIDEO),
            "-vf", video_filter,
            "-map", "0:v:0",
            "-map", "0:a?",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-c:a", "copy",
            "-movflags", "+faststart",
            str(output_path),
        ]

        subprocess.run(command, check=True)

        print(f"SUCCESS: {output_path}")

    print("\nALL SIX VIDEOS RENDERED SUCCESSFULLY.")
    print(f"Output folder: {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    main()
