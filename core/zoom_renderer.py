
import json
import subprocess
from fractions import Fraction
from pathlib import Path

from utils.ffmpeg import get_ffmpeg, get_ffprobe


def _number(value):
    """Format numbers for FFmpeg expressions."""
    return f"{float(value):.6f}".rstrip("0").rstrip(".")


def _progress_curve(effect, p):
    """Return an animation curve from 0 to 1."""

    if effect == "quick_zoom_in":
        return f"(1-pow(1-({p}),3))"

    if effect == "smooth_zoom_in":
        return f"(0.5-0.5*cos(PI*({p})))"

    if effect == "quick_zoom_out":
        return f"pow(({p}),3)"

    if effect == "smooth_zoom_out":
        return f"(({p})*({p})*(3-2*({p})))"

    if effect == "punch_zoom":
        return (
            f"(({p})+0.12*sin(2*PI*({p}))*"
            f"(1-({p})))"
        )

    if effect == "dynamic_zoom":
        return (
            f"(({p})+0.08*sin(4*PI*({p}))*"
            f"sin(PI*({p})))"
        )

    raise ValueError(f"Unknown zoom effect: {effect}")


def build_timeline_zoom_filter(
    width,
    height,
    zoom_plan,
    fps=30.0,
):
    """
    Build a centered zoom animation.

    - Every transition gets its own animation.
    - Zoom alternates between zoom-in and zoom-out.
    - Zoom level remains stable between transitions.
    - The center of the frame is always the zoom anchor.
    """

    if width <= 0 or height <= 0:
        raise ValueError("Invalid video dimensions.")

    if not zoom_plan:
        raise ValueError("Zoom plan is empty.")

    if fps <= 0:
        raise ValueError("Invalid video frame rate.")

    zoom_expression = "1"
    previous_level = 1.0

    fps_expression = _number(fps)
    current_time = f"(on/{fps_expression})"

    for index, item in enumerate(zoom_plan):

        transition_time = float(item["time"])
        strength = float(item["strength"])
        duration = min(float(item["duration"]), 0.60)

        if not 1.0 < strength <= 2.0:
            raise ValueError("Invalid zoom strength.")

        if duration <= 0:
            raise ValueError("Invalid zoom duration.")

        if transition_time < 0:
            raise ValueError("Transition time cannot be negative.")

        # Alternate zoom levels:
        # 1st: zoom in
        # 2nd: zoom out
        # 3rd: zoom in
        # 4th: zoom out
        target_level = (
            strength if index % 2 == 0 else 1.0
        )

        start = _number(transition_time)
        end = _number(transition_time + duration)

        progress = (
            f"max(0,min(1,"
            f"({current_time}-{start})/{_number(duration)}))"
        )

        curve = _progress_curve(
            item["effect"],
            progress,
        )

        animated_zoom = (
            f"({_number(previous_level)}+"
            f"({_number(target_level)}-"
            f"{_number(previous_level)})*({curve}))"
        )

        # Keep the previous zoom before the transition.
        # Animate during the transition.
        # Hold the new zoom level afterwards.
        zoom_expression = (
            f"if(lt({current_time},{start}),"
            f"({zoom_expression}),"
            f"if(lt({current_time},{end}),"
            f"{animated_zoom},"
            f"{_number(target_level)}))"
        )

        previous_level = target_level

    # zoompan calculates the crop around the exact center.
    # x and y keep the center fixed during zoom in/out.
    return (
        f"zoompan="
        f"z='{zoom_expression}':"
        f"x='iw/2-iw/zoom/2':"
        f"y='ih/2-ih/zoom/2':"
        f"d=1:"
        f"s={width}x{height}:"
        f"fps={fps_expression}"
    )


def _get_video_properties(video_path):
    """Read video dimensions and frame rate using ffprobe."""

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
    streams = data.get("streams", [])

    if not streams:
        raise RuntimeError("No video stream found.")

    stream = streams[0]

    width = int(stream["width"])
    height = int(stream["height"])

    frame_rate = (
        stream.get("avg_frame_rate")
        or stream.get("r_frame_rate")
        or "30/1"
    )

    try:
        fps = float(Fraction(frame_rate))
    except (ValueError, ZeroDivisionError):
        fps = 30.0

    if fps <= 0:
        fps = 30.0

    return width, height, fps


def apply_zoom_effects(
    video_path,
    zoom_plan,
    output_path=None,
):
    """Apply the complete smart zoom plan to a video."""

    video_path = Path(video_path)

    if not video_path.exists():
        raise FileNotFoundError(video_path)

    if not zoom_plan:
        raise ValueError("Zoom plan is empty.")

    width, height, fps = _get_video_properties(
        video_path
    )

    print("\nZoom renderer settings:")
    print(f"Resolution: {width}x{height}")
    print(f"Frame rate: {fps:.3f} FPS")
    print(f"Zoom transitions: {len(zoom_plan)}")
    print("Zoom center: Frame center")

    video_filter = build_timeline_zoom_filter(
        width,
        height,
        zoom_plan,
        fps=fps,
    )

    if output_path is None:
        output_path = video_path.with_name(
            video_path.stem
            + "_Zoomed"
            + video_path.suffix
        )
    else:
        output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    command = [
        get_ffmpeg(),
        "-y",
        "-i", str(video_path),

        "-map", "0:v:0",
        "-map", "0:a?",

        "-vf", video_filter,

        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-pix_fmt", "yuv420p",

        "-c:a", "copy",

        "-map_metadata", "0",
        "-movflags", "+faststart",

        str(output_path),
    ]

    subprocess.run(command, check=True)

    if not output_path.exists():
        raise RuntimeError("Zoom output was not created.")

    if output_path.stat().st_size == 0:
        raise RuntimeError("Zoom output file is empty.")

    return str(output_path)
