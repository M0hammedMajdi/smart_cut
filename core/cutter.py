
from pathlib import Path
from utils.ffmpeg import get_ffmpeg, get_video_info, run_command


def cut_video(video_path, silences, padding=0.5):
    video_path = Path(video_path)
    duration = get_video_info(str(video_path))

    sections = []
    current = 0.0

    for silence in sorted(silences, key=lambda x: x["start"]):
        # Keep padding around speech on both sides
        remove_start = silence["start"] + padding
        remove_end = silence["end"] - padding

        # Skip silence if padding leaves no removable section
        if remove_end <= remove_start:
            continue

        if remove_start > current:
            sections.append((current, remove_start))

        current = max(current, remove_end)

    if current < duration:
        sections.append((current, duration))

    if not sections:
        raise RuntimeError("No video sections to keep.")

    filters = []

    for i, (start, end) in enumerate(sections):
        filters.append(
            f"[0:v]trim=start={start}:end={end},"
            f"setpts=PTS-STARTPTS[v{i}]"
        )
        filters.append(
            f"[0:a]atrim=start={start}:end={end},"
            f"asetpts=PTS-STARTPTS[a{i}]"
        )

    inputs = "".join(
        f"[v{i}][a{i}]" for i in range(len(sections))
    )

    filters.append(
        f"{inputs}concat=n={len(sections)}:v=1:a=1[outv][outa]"
    )

    output_path = video_path.with_name(
        video_path.stem + "_Cut" + video_path.suffix
    )

    command = [
        get_ffmpeg(),
        "-y",
        "-i", str(video_path),
        "-filter_complex", ";".join(filters),
        "-map", "[outv]",
        "-map", "[outa]",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "18",
        "-c:a", "aac",
        "-b:a", "192k",
        str(output_path)
    ]

    run_command(command)

    return str(output_path)
