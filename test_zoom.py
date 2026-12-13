
from core.timeline import build_timeline
from core.zoom_engine import build_zoom_plan


video_duration = 40

silences = [
    {"start": 10, "end": 15},
    {"start": 25, "end": 30}
]

timeline = build_timeline(
    video_duration,
    silences,
    padding=0.5
)

zoom_plan = build_zoom_plan(
    timeline,
    strength=1.3,
    animation_speed="medium",
    seed=42
)

print("\nSMART ZOOM PLAN:")

for item in zoom_plan:
    print(item)

print("\nTOTAL ZOOM EFFECTS:")
print(len(zoom_plan))

print("\nFINAL VIDEO DURATION:")
print(timeline["total_duration"])
