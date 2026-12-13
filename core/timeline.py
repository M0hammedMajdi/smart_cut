
def build_timeline(video_duration, silences, padding=0.5):
    """
    Build a timeline of video sections to keep.

    Each section contains:
    - source_start
    - source_end
    - output_start
    - output_end
    - duration
    """

    removal_ranges = []

    # Calculate the actual silence portions to remove
    for silence in sorted(silences, key=lambda x: x["start"]):
        start = silence["start"] + padding
        end = silence["end"] - padding

        start = max(0.0, start)
        end = min(video_duration, end)

        if end > start:
            removal_ranges.append((start, end))

    # Merge overlapping removal ranges
    merged = []

    for start, end in removal_ranges:
        if merged and start <= merged[-1][1]:
            merged[-1] = (
                merged[-1][0],
                max(merged[-1][1], end)
            )
        else:
            merged.append((start, end))

    # Build the remaining video sections
    sections = []
    current = 0.0
    output_position = 0.0

    for start, end in merged:
        if start > current:
            section_duration = start - current

            sections.append({
                "source_start": current,
                "source_end": start,
                "output_start": output_position,
                "output_end": output_position + section_duration,
                "duration": section_duration
            })

            output_position += section_duration

        current = max(current, end)

        # Add the final section
    if current < video_duration:
        section_duration = video_duration - current

        sections.append({
            "source_start": current,
            "source_end": video_duration,
            "output_start": output_position,
            "output_end": output_position + section_duration,
            "duration": section_duration
        })

        output_position += section_duration

    # Detect transitions between sections
    transitions = []

    for i in range(len(sections) - 1):
        transitions.append({
            "time": sections[i]["output_end"],
            "from_section": i,
            "to_section": i + 1
        })

    return {
        "sections": sections,
        "transitions": transitions,
        "total_duration": output_position
    }

    for i in range(len(sections) - 1):
        transitions.append({
            "time": sections[i]["output_end"],
            "from_section": i,
            "to_section": i + 1
        })

    final_duration = sections[-1]["output_end"] if sections else 0.0

    return {
        "sections": sections,
        "transitions": transitions,
        "total_duration": final_duration
    }
