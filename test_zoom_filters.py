
from core.zoom_filters import build_zoom_filter

effects = [
    "quick_zoom_in",
    "smooth_zoom_in",
    "quick_zoom_out",
    "smooth_zoom_out",
    "punch_zoom",
    "dynamic_zoom",
]

for effect in effects:
    print("\n" + "=" * 50)
    print("EFFECT:", effect)

    zoom_filter = build_zoom_filter(
        effect=effect,
        strength=1.3,
        animation_speed="medium",
        fps=30,
        width=1920,
        height=1080,
    )

    print(zoom_filter)

print("\nALL FILTERS GENERATED SUCCESSFULLY.")

