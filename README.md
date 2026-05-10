# MediaConvert Job Launcher

A CLI tool for transcoding media files using either **AWS MediaConvert** (cloud) or a **local Docker** environment (cost-free). Supports intelligent job templates, parallel processing, AI-powered source separation, watermarking, and thumbnail generation.

---

## Features

| Feature | AWS Mode | Local Docker Mode |
|---|---|---|
| Video transcoding | ✅ | ✅ (FFmpeg) |
| Audio extraction | ✅ | ✅ (FFmpeg / SoX) |
| Vocal/instrumental separation | ❌ | ✅ (Demucs AI) |
| Parallel processing | ✅ (per-file jobs) | ✅ (ThreadPool) |
| Watermark overlay | ✅ (Image Inserter) | ✅ (FFmpeg overlay) |
| Thumbnail generation | ✅ (Frame Capture) | ✅ (FFmpeg) |
| Speech-to-text transcription | ✅ (AWS Transcribe) | ✅ (Whisper / Meta MMS) |
| GPU acceleration | ❌ | ✅ (NVIDIA Docker) |
| Rich progress UI | ✅ | ✅ |
| Web Dashboard | ❌ | ✅ (React / FastAPI) |

---

## Project Structure

```
mediaconvert/
├── src/
│   └── mediaconvert/          # Core Python package
│       ├── main.py            # Entry point
│       ├── cli.py             # Argument parsing
│       ├── mms_transcribe.py  # MMS Inference script
│       ├── pipeline.py        # AWS MediaConvert pipeline
│       ├── local_jobs.py      # Local Docker pipeline
│       ├── inputs.py          # File resolution & interactive wizard
│       ├── templates.py       # Job template loading & manipulation
│       ├── settings.py        # Constants and configuration
│       ├── aws_clients.py     # Boto3 session factory
│       └── app.py             # CDK infrastructure stack
├── src/mediaconvert/templates/  # JSON job templates for AWS MediaConvert
├── tests/
│   └── python/unit/           # Pytest unit tests
├── Dockerfile                 # CUDA-enabled image for local processing
├── requirements.txt           # Runtime dependencies
├── tox.ini                    # Test runner configuration
└── infra/
    └── python/                # CDK infrastructure config
```

---

## Requirements

### For AWS mode
- Python 3.10+
- `boto3`, `rich` (see `requirements.txt`)
- AWS credentials configured (profile: `personal`, region: `us-east-1`)
- MediaConvert IAM Role ARN set in `src/mediaconvert/settings.py`

### For Local Docker mode
- Docker installed and running
- For GPU acceleration: NVIDIA Container Toolkit (`nvidia-docker2`)

---

## Setup

### 1. Install Python dependencies
```bash
pip install -r requirements.txt
```

### 2. (Optional) Deploy the IAM Role via CDK
```bash
cd infra/python
cdk deploy
```

### 3. Run from the src directory
```bash
cd src
python -m mediaconvert.main [options]
```

Or run directly:
```bash
PYTHONPATH=src python src/mediaconvert/main.py [options]
```

---

## AWS Mode Usage

### Basic transcoding
```bash
python -m mediaconvert.main --job-type video-to-video --preset youtube-high \
  --input-folder /path/to/videos --dest-folder /path/to/output
```

### List available templates and presets
```bash
python -m mediaconvert.main --list-templates
python -m mediaconvert.main --list-presets
```

### Extract audio from video
```bash
python -m mediaconvert.main --job-type video-to-audio --preset all \
  --input-files /path/to/video.mp4 --dest-folder /output
```

### Audio format conversion
```bash
python -m mediaconvert.main --job-type audio-to-audio --preset left-channel \
  --input-files song.mp3 --dest-folder /output
```

### Override output encoding settings
```bash
python -m mediaconvert.main --job-type video-to-video \
  --input-folder /tmp/videos \
  --output-container MOV \
  --output-video-codec H_265 \
  --output-bitrate 5000000
```

### Add a watermark overlay (optional)
```bash
python -m mediaconvert.main --job-type video-to-video --preset youtube-high \
  --input-folder /tmp/videos --dest-folder /output \
  --watermark /path/to/logo.png
```

### Generate a thumbnail alongside the output
```bash
python -m mediaconvert.main --job-type video-to-video --preset youtube-high \
  --input-folder /tmp/videos --dest-folder /output \
  --thumbnail
```

### Run the interactive wizard
```bash
python -m mediaconvert.main --interactive
```

---

## Web Dashboard

The project now includes a premium web interface for managing jobs visually. It features a modern dark mode dashboard, real-time job monitoring, and a guided form for complex configurations.

### 1. Setup
Ensure you have installed the additional web dependencies:
```bash
pip install fastapi uvicorn python-multipart
cd web-ui && npm install
```

### 2. Launch
Run the convenience script from the root directory:
```powershell
./run_web.ps1
```
The dashboard will be available at `http://localhost:5173` and the API at `http://localhost:8000`.

---

## Local Docker Mode Usage

Local mode bypasses AWS entirely, using FFmpeg, SoX, and Demucs running inside a Docker container. All input/output directories are mounted as volumes — no files leave your machine.

### Step 1: Build the Docker image (once)
Choose the version that matches your hardware:

**For CPU-only (smaller image):**
```bash
docker build -t mediaconvert-local -f dockerfile.cpu .
```

**For GPU (NVIDIA required):**
```bash
docker build -t mediaconvert-local -f dockerfile.gpu .
```

> **Note**: Both images support Whisper and MMS. The GPU version is significantly faster for transcription and AI separation.

### Step 2: Run local jobs with `--local`
```bash
python -m mediaconvert.main --local --job-type video-to-video --preset youtube-high \
  --input-folder /path/to/videos --dest-folder /path/to/output
```

### Enable GPU acceleration
Requires [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html).
```bash
python -m mediaconvert.main --local --gpu --job-type video-to-audio --preset vocals \
  --input-files song.mp4 --dest-folder /output
```

### AI vocal separation (local)
The `vocals` and `instrumental` presets use **Demucs** for true AI-based source separation:
```bash
# Extract vocals only
python -m mediaconvert.main --local --job-type video-to-audio --preset vocals \
  --input-files concert.mp4 --dest-folder /output

# Extract instrumental (no vocals)
python -m mediaconvert.main --local --job-type audio-to-audio --preset instrumental \
  --input-files song.mp3 --dest-folder /output
```

### Watermark (local)
```bash
python -m mediaconvert.main --local --job-type video-to-video --preset youtube-high \
  --input-folder /tmp/videos --dest-folder /output \
  --watermark /path/to/logo.png
```

### Thumbnail (local)
```bash
python -m mediaconvert.main --local --job-type video-to-video \
  --input-folder /tmp/videos --dest-folder /output \
  --thumbnail
```

---

## JSON Configuration File

You can define your job parameters in a JSON file to automate repetitive tasks or store complex configurations.

### Usage
```bash
python -m mediaconvert.main --config job.json
```

### Configuration Parameters
The JSON file can contain any of the following keys:

| Key | Type | Description |
|---|---|---|
| `job_type` | string | `video-to-video`, `video-to-audio`, or `audio-to-audio` |
| `preset` | string | Preset name (e.g. `youtube-high`, `vocals`, `instrumental`) |
| `input_folder` | string | Path to a folder of input files |
| `input_filter` | string | Glob pattern (e.g. `*.mp4`, `**/clip_*.mov`) |
| `input_files` | list | List of explicit absolute file paths |
| `dest_folder` | string | Local destination folder for output files |
| `watermark` | string | Path to a PNG image file for overlay |
| `thumbnail` | boolean | Generate a thumbnail image alongside video outputs |
| `transcribe` | boolean | Enable speech-to-text transcription |
| `transcriber`| string | Transcription engine (`whisper` or `mms`). Default is `whisper` |
| `language` | string | Language code for transcription (e.g. `en`, `fr`, `ewe`) |
| `local` | boolean | Run job locally with Docker if `true` |
| `gpu` | boolean | Enable GPU acceleration for local jobs |
| `whisper_model`| string | `tiny`, `base`, `small`, `medium`, `large` |
| `mms_model`| string | HuggingFace MMS model ID (e.g. `facebook/mms-1b-all`) |
| `output_settings`| object | Object containing encoding overrides |

### Example `job.json`
```json
{
    "job_type": "audio-to-audio",
    "preset": "vocals",
    "input_files": ["/home/user/Music/song.mp3"],
    "dest_folder": "/home/user/Music/Output",
    "transcribe": true,
    "local": true,
    "gpu": false,
    "output_settings": {
        "audio_codec": "MP3",
        "bitrate": 192000
    }
}
```

### Rules & Precedence
1. **CLI Overrides**: Command line arguments take precedence over JSON values. For example, if your JSON has `"local": true` but you run with `--local=false` on the CLI, the CLI flag wins.
2. **Input Selection**: If `input_files` is provided in the JSON, it takes precedence over `input_folder` and `input_filter`.
3. **Paths**: It is recommended to use **absolute paths** in the JSON file to ensure reliability across different working directories.

---

## Job Types & Presets

### `video-to-video`
Transcode video to a different format or quality level.

| Preset | Description |
|---|---|
| `youtube-high` | 1080p, H.264 slow preset, CRF 18, 192k AAC |
| `youtube-medium` | 720p, H.264 fast preset, CRF 23, 128k AAC |
| `youtube-low` | 480p, H.264 very fast, CRF 28, 96k AAC |
| `facebook` | Same as youtube-medium, optimized for Facebook |
| `instagram` | 1080p, scaled to fit, MP4 |
| *(none)* | Default template encoding |

### `video-to-audio`
Extract or separate audio from a video file.

| Preset | Local Tool | Description |
|---|---|---|
| `all` | FFmpeg | Extract full audio track as MP3 |
| `left-channel` | FFmpeg | Extract left stereo channel only |
| `right-channel` | FFmpeg | Extract right stereo channel only |
| `vocals` | Demucs | AI separation — vocals only |
| `instrumental` | Demucs | AI separation — no vocals |

### `audio-to-audio`
Convert or process audio files.

| Preset | Local Tool | Description |
|---|---|---|
| `all` | SoX | Convert full audio |
| `left-channel` | SoX | Extract left channel |
| `right-channel` | SoX | Extract right channel |
| `vocals` | Demucs | AI separation — vocals only |
| `instrumental` | Demucs | AI separation — no vocals |

---

## CLI Reference

```
usage: main.py [-h]
               [--job-type {video-to-video,video-to-audio,audio-to-audio}]
               [--preset PRESET]
               [--input-folder INPUT_FOLDER]
               [--input-filter INPUT_FILTER]
               [--input-files INPUT_FILES [INPUT_FILES ...]]
               [--dest-folder DEST_FOLDER]
               [--output-container OUTPUT_CONTAINER]
               [--output-video-codec OUTPUT_VIDEO_CODEC]
               [--output-audio-codec OUTPUT_AUDIO_CODEC]
               [--output-bitrate OUTPUT_BITRATE]
               [--interactive]
               [--local]
               [--gpu]
               [--watermark WATERMARK]
               [--thumbnail]
               [--transcribe]
               [--language LANGUAGE]
               [--whisper-model {tiny,base,small,medium,large}]
               [--transcriber {whisper,mms}]
               [--mms-model MMS_MODEL]
               [--list-templates]
               [--list-presets]
```

| Flag | Description |
|---|---|
| `--job-type` | Type of conversion (`video-to-video`, `video-to-audio`, `audio-to-audio`) |
| `--preset` | Preset name for the job type |
| `--input-folder` | Folder of input files |
| `--input-filter` | Glob filter within input folder (e.g. `*.mp4`) |
| `--input-files` | One or more explicit file paths |
| `--dest-folder` | Local destination folder for output files |
| `--output-container` | Override output container (e.g. `MOV`, `MP4`) |
| `--output-video-codec` | Override video codec (e.g. `H_264`, `H_265`) |
| `--output-audio-codec` | Override audio codec (e.g. `AAC`, `MP3`) |
| `--output-bitrate` | Override bitrate in bits/second |
| `--interactive` | Launch interactive job creation wizard |
| `--local` | Run job locally with Docker instead of AWS |
| `--gpu` | Enable GPU acceleration (local mode, requires NVIDIA Docker) |
| `--watermark` | Path to a PNG image to overlay on video outputs (optional) |
| `--thumbnail` | Generate a thumbnail image alongside video outputs |
| `--transcribe` | Transcribe audio output to text after job completes |
| `--transcriber` | Transcription engine to use (`whisper` or `mms`). Default: `whisper` |
| `--language` | Language code for transcription (e.g. `en`, `fr`, `ewe`). Default: `en` |
| `--whisper-model` | Whisper model size: `tiny`, `base`, `small`, `medium`, `large`. Default: `base` |
| `--mms-model` | MMS model ID for local transcription. Default: `facebook/mms-1b-all` |
| `--list-templates` | Print available templates and exit |
| `--list-presets` | Print available presets by job type and exit |

---

## Transcription (Speech-to-Text)

Add `--transcribe` to any audio job to automatically convert the output audio to text. Works with both AWS and Local modes.

### Local (Whisper inside Docker)
Whisper runs entirely within the Docker container — no API keys required, works offline.

```bash
# Separate vocals from a video, then transcribe
python -m mediaconvert.main --local --job-type video-to-audio --preset vocals \
  --input-files interview.mp4 --dest-folder /output \
  --transcribe --language en

# Transcribe a whole audio track in French with a higher-quality model
python -m mediaconvert.main --local --job-type audio-to-audio --preset all \
  --input-files speech.mp3 --dest-folder /output \
  --transcribe --language fr --whisper-model medium
```

Produces alongside the audio:
- `interview.txt` — plain text transcript
- `interview.srt` — subtitle file
- `interview.vtt` — WebVTT subtitle file

**Whisper model sizes** (accuracy vs speed trade-off):

| Model | VRAM | Relative Speed |
|---|---|---|
| `tiny` | ~1 GB | Fastest |
| `base` | ~1 GB | Fast (default) |
| `small` | ~2 GB | Balanced |
| `medium` | ~5 GB | Accurate |
| `large` | ~10 GB | Most accurate |

### Local (MMS inside Docker)
For languages unsupported or poorly supported by Whisper (like Ewe, Yoruba, Igbo, and other African languages), you can use Meta's Massively Multilingual Speech (MMS) models via HuggingFace pipelines.

```bash
# Transcribe Yoruba using the default mms-1b-all model
python -m mediaconvert.main --local --job-type audio-to-audio --preset all \
  --input-files song.mp3 --dest-folder /output \
  --transcribe --transcriber mms --language yor
```

By default, this will download and use `facebook/mms-1b-all` (approx. 4GB) into your local HuggingFace cache folder upon first run. You can specify a different MMS model using `--mms-model`.

### AWS (Amazon Transcribe)
When running in AWS mode, the output audio is automatically re-uploaded to a temporary S3 bucket and submitted to Amazon Transcribe. The resulting transcript is downloaded to `--dest-folder`.

```bash
python -m mediaconvert.main --job-type video-to-audio --preset all \
  --input-files interview.mp4 --dest-folder /output \
  --transcribe --language en
```

> **Note:** AWS Transcribe language codes use a region suffix (e.g. `en` → `en-US`, `fr` → `fr-FR`). The tool auto-converts short codes for English; for other languages pass the full code (e.g. `fr-FR`, `es-ES`).

---

## Input Selection

- `--input-files` takes precedence if provided
- Otherwise `--input-folder` is used with `--input-filter`
- Default glob filters per job type:
  - `video-to-video`: `*.mov`
  - `video-to-audio`: `*.mov`
  - `audio-to-audio`: `*.mp3`

---

## Running Tests

```bash
# Run full test suite (uses tox virtual env)
conda run -n mediaconvert tox

# Or run directly with pytest
PYTHONPATH=src pytest tests/python/unit/ --cov=src/mediaconvert --cov-report=term-missing
```

---

## Extending the Project

- **New presets**: Add a JSON file to `src/mediaconvert/templates/` following the naming convention `<job-type>-<preset>.json`
- **New job types**: Add to `JOB_TYPES` in `settings.py`, create a template, and map a local command in `local_jobs.py`
- **New output settings**: Add to `apply_output_settings()` in `templates.py`
- **New CLI flags**: Add to `parse_args()` in `cli.py` and wire them through `main.py`
