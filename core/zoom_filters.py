
import math


def build_zoom_filter(
    effect,
    strength=1.3,
    animation_speed="medium",
    fps=30,
    width=1920,
    height=1080,
):
    effects = {
        "quick_zoom_in",
        "smooth_zoom_in",
        "quick_zoom_out",
        "smooth_zoom_out",
        "punch_zoom",
        "dynamic_zoom",
    }

    speeds = {
        "fast": 0.35,
        "medium": 0.60,
        "smooth": 0.90,
    }

    if effect not in effects:
        raise ValueError(f"Unknown effect: {effect}")

    if not 1.0 < strength <= 2.0:
        raise ValueError("Strength must be between 1.0 and 2.0.")

    if animation_speed not in speeds:
        raise ValueError("Invalid animation speed.")

    if fps <= 0 or width <= 0 or height <= 0:
        raise ValueError("Invalid video dimensions or FPS.")

    frames = max(2, round(speeds[animation_speed] * fps))

    # Linear and smooth animation progress
    linear = f"min(on/{frames}\\,1)"
    smooth = f"(1-cos(PI*{linear}))/2"

    if effect == "quick_zoom_in":
        zoom = f"1+({strength}-1)*{linear}"

    elif effect == "smooth_zoom_in":
        zoom = f"1+({strength}-1)*{smooth}"

    elif effect == "quick_zoom_out":
        zoom = f"{strength}-({strength}-1)*{linear}"

    elif effect == "smooth_zoom_out":
        zoom = f"{strength}-({strength}-1)*{smooth}"

    elif effect == "punch_zoom":
        zoom = (
            f"if(lt(on\\,{frames}/2)\\,"
            f"1+({strength}-1)*(on/({frames}/2))\\,"
            f"{strength}-({strength}-1)*"
            f"((on-{frames}/2)/({frames}/2)))"
        )

    else:
        zoom = (
            f"if(lt(on\\,{frames})\\,"
            f"1+({strength}-1)*"
            f"(0.5-0.5*cos(2*PI*on/{frames}))\\,1)"
        )

    return (
        f"zoompan=z='{zoom}':"
        f"x='iw/2-iw/zoom/2':"
        f"y='ih/2-ih/zoom/2':"
        f"d=1:"
        f"s={width}x{height}:"
        f"fps={fps}"
    )
