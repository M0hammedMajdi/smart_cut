import re
from utils.ffmpeg import get_ffmpeg, get_video_info, run_command


def analyze_silence(video_path, noise_db=-35, min_silence=1.0):

    duration = get_video_info(video_path)

    command = [
        get_ffmpeg(),
        "-hide_banner",
        "-i", video_path,
        "-af", f"silencedetect=noise={noise_db}dB:d={min_silence}",
        "-f", "null",
        "-"
    ]

    result = run_command(command)

    log = result.stderr

    starts = re.findall(r"silence_start:\s*([\d.]+)", log)
    ends = re.findall(r"silence_end:\s*([\d.]+)", log)

    silences = []

    for i, start in enumerate(starts):
        start = float(start)

        if i < len(ends):
            end = float(ends[i])
        else:
            end = duration

        silences.append({
            "start": start,
            "end": end,
            "duration": end - start
        })

    return silences