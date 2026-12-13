
from core.timeline import build_timeline

video_duration = 40

silences = [
    {"start": 10, "end": 15},
    {"start": 25, "end": 30}
]

result = build_timeline(
    video_duration,
    silences,
    padding=0.5
)

print("\nVIDEO SECTIONS:")

for section in result["sections"]:
    print(section)

print("\nZOOM TRANSITIONS:")

for transition in result["transitions"]:
    print(transition)

print("\nFINAL DURATION:")
print(result["total_duration"])
