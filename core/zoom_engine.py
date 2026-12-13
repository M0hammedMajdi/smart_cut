
import random


ZOOM_EFFECTS = [
    "quick_zoom_in",
    "smooth_zoom_in",
    "quick_zoom_out",
    "smooth_zoom_out",
    "punch_zoom",
    "dynamic_zoom",
]

ANIMATION_SPEEDS = {
    "fast": 0.35,
    "medium": 0.60,
    "smooth": 0.90,
}


def build_zoom_plan(
    timeline,
    strength=1.3,
    animation_speed="medium",
    seed=None
):
    """
    Generate a random zoom effect for every timeline transition.

    This module only creates the effect plan.
    It does not modify or render the video.
    """

    if not 1.0 < strength <= 2.0:
        raise ValueError("Zoom strength must be between 1.0 and 2.0.")

    if animation_speed not in ANIMATION_SPEEDS:
        raise ValueError(
            "Animation speed must be fast, medium, or smooth."
        )

    rng = random.Random(seed)

    duration = ANIMATION_SPEEDS[animation_speed]

    sections = timeline["sections"]
    transitions = timeline["transitions"]

    zoom_plan = []
    previous_effect = None

    for transition in transitions:
        available_effects = [
            effect for effect in ZOOM_EFFECTS
            if effect != previous_effect
        ]

        selected_effect = rng.choice(available_effects)

        time = transition["time"]

        from_index = transition["from_section"]
        to_index = transition["to_section"]

        previous_section = sections[from_index]
        next_section = sections[to_index]

        # Available time around the transition
        before_duration = min(
            duration / 2,
            time - previous_section["output_start"]
        )

        after_duration = min(
            duration / 2,
            next_section["output_end"] - time
        )

        zoom_plan.append({
            "time": time,
            "effect": selected_effect,
            "strength": strength,
            "duration": duration,
            "start_time": time - before_duration,
            "end_time": time + after_duration,
            "from_section": from_index,
            "to_section": to_index,
        })

        previous_effect = selected_effect

    return zoom_plan
