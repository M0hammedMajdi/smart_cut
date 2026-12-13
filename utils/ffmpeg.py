
import subprocess
import json
import shutil


def get_ffmpeg():
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("FFmpeg is not installed or not in PATH")
    return path


def get_ffprobe():
    path = shutil.which("ffprobe")
    if not path:
        raise RuntimeError("FFprobe is not installed or not in PATH")
    return path


def get_video_info(video_path):
    video_path = str(video_path).strip().strip('"').strip("'")

    command = [
        get_ffprobe(),
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json",
        video_path
    ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True
    )

    data = json.loads(result.stdout)
    return float(data["format"]["duration"])


def run_command(command):
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace"
    )
