# SmartCut Studio

**SmartCut Studio** is a desktop application that automatically removes silences (dead air) from videos, making them shorter and tighter — with optional **Smart Zoom** animations on every cut to make the edits look natural instead of jump cuts.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![FFmpeg](https://img.shields.io/badge/FFmpeg-required-007808)
![License](https://img.shields.io/badge/License-MIT-green)

---

## Features

- **Silence detection** powered by FFmpeg's `silencedetect` filter.
- **Configurable detection** — noise threshold (dB), minimum silence length, and padding around speech.
- **Manual review** — see every detected silence with its start, end and duration, and choose exactly which ones to remove.
- **Smart Zoom** — optionally adds a centered zoom animation on each cut transition, with six effect styles and adjustable strength and speed.
- **Clean export** — renders the edited video to MP4 (H.264 video + AAC audio) with a single click.
- **Modern dark interface** built with CustomTkinter.

## How It Works

```
Video ──► Analyze silence ──► Choose silences to remove ──► Build timeline
                                                                │
        Export MP4 ◄── Apply zoom effects ◄── Zoom plan ◄───────┘
```

1. **Analyze** — FFmpeg scans the audio track and reports every silence longer than the minimum duration below the noise threshold.
2. **Timeline** — the removable parts of each silence (after keeping a small padding around speech) are cut out, and the remaining sections are joined together.
3. **Smart Zoom** (optional) — each join between two sections is a transition; a zoom animation is assigned to every transition and rendered with FFmpeg.
4. **Export** — the final video is encoded to MP4.

## Requirements

- **Python 3.10+**
- **FFmpeg** and **FFprobe** installed and available in your system `PATH`
- Python packages listed in [`requirements.txt`](requirements.txt)

## Installation

```bash
git clone https://github.com/M0hammedMajdi/smart_cut.git
cd smart_cut
pip install -r requirements.txt
```

Make sure FFmpeg is installed:

```bash
ffmpeg -version
ffprobe -version
```

## Usage

```bash
python main.py
```

1. **Choose a video** from the Overview page.
2. Adjust the settings if needed:
   | Setting | Default | Description |
   | --- | --- | --- |
   | Noise threshold | `-35 dB` | Audio below this level counts as silence. |
   | Minimum silence | `1.0 s` | Silences shorter than this are ignored. |
   | Padding | `0.5 s` | Audio kept before and after each silence, so speech is not clipped. |
3. Click **Analyze** and review the detected silences. Uncheck any silence you want to keep.
4. Open the **Smart Zoom** page to enable/disable zoom animations per transition, and tune the zoom strength (`1.0`–`2.0`, default `1.30`) and speed (`fast`, `medium`, `smooth`).
5. Click **Export**, choose where to save, and SmartCut Studio renders `<video-name>_SmartCut.mp4`.

### Smart Zoom effects

`quick_zoom_in`, `smooth_zoom_in`, `quick_zoom_out`, `smooth_zoom_out`, `punch_zoom`, `dynamic_zoom`

## Building a Standalone Executable

A PyInstaller spec file is included:

```bash
pip install pyinstaller
pyinstaller "SmartCut Studio.spec"
```

The executable is created in `dist/SmartCut Studio/`. FFmpeg still needs to be available in `PATH` on the target machine.

## Project Structure

```
smart_cut/
├── main.py                  # SmartCut Studio GUI (CustomTkinter) and export workflow
├── core/
│   ├── analyzer.py          # Silence detection via FFmpeg silencedetect
│   ├── cutter.py            # Cut silences out and concatenate remaining sections
│   ├── timeline.py          # Build keep-sections, transitions and output timeline
│   ├── zoom_engine.py       # Generate a zoom effect plan for each transition
│   ├── zoom_filters.py      # FFmpeg zoom filter/curve definitions
│   └── zoom_renderer.py     # Render the zoom plan with FFmpeg
├── utils/
│   └── ffmpeg.py            # FFmpeg/FFprobe helpers and video info
├── test_*.py                # Manual test scripts
├── requirements.txt
└── SmartCut Studio.spec     # PyInstaller build configuration
```

## Tests

The scripts in the project root are small manual checks, for example:

```bash
python test_analyzer.py   # prompts for a video path and prints detected silences
python test_zoom.py       # builds a sample timeline and prints the zoom plan
python test_zoom_filters.py
```

## Notes

- Video files and generated outputs are not stored in this repository; bring your own video or use a path from `INPUT/` if you have one locally.
- The output file is never allowed to overwrite the source video.
- Processing runs in background threads so the interface stays responsive.

## License

This project is licensed under the MIT License.
