# MediaConvert Job Launcher

This project is a simple AWS MediaConvert job launcher that uploads local input files to a temporary S3 bucket, starts MediaConvert jobs using JSON templates, waits for completion, downloads outputs, and cleans up the temporary bucket.

## Features

- Template-driven MediaConvert job settings based on job type
- Support for different job types: video-to-video, video-to-audio, audio-to-audio
- Configurable input selection:
  - folder path + glob filter
  - explicit file paths list
- CLI support for specifying job types, templates, input sources, and output settings
- Interactive job creation wizard with guided prompts
- Automatic temporary bucket creation and cleanup
- Download of output assets from S3 to a local destination folder

## Project Structure

- `main.py` - main application logic and CLI entrypoint with interactive wizard support
- `templates/video-to-video.json` - template for video format conversion
- `templates/video-to-audio.json` - template for extracting audio from video
- `templates/audio-to-audio.json` - template for audio format conversion
- `app.py` - CDK stack for creating the MediaConvert IAM role
- `cdk.json`, `trust-policy.json` - supporting AWS CDK files

## Requirements

- Python 3.10+ (or compatible)
- `boto3` installed
- AWS credentials configured for the chosen profile
- MediaConvert IAM role ARN configured in `main.py`

## Configuration

Edit `main.py` to set the following values:

- `PROFILE_NAME` - AWS CLI profile name
- `SOURCE_FOLDER` - default input folder when `--input-folder` is not provided
- `DEST_FOLDER` - local output download folder
- `REGION` - AWS region for MediaConvert
- `ROLE_ARN` - ARN of the MediaConvert service role

## Job Types and Templates

Job settings are read from JSON files in the `templates/` folder based on the job type and optional preset.

### Conversion jobs
These jobs transform input formats without extracting a separate component.

- `video-to-video.json` - convert video to different video format/codec (default)
- `video-to-video-youtube-high.json` - YouTube high quality (1080p, high bitrate)
- `video-to-video-youtube-medium.json` - YouTube medium quality (720p, medium bitrate)
- `video-to-video-youtube-low.json` - YouTube low quality (480p, lower bitrate)
- `video-to-video-facebook.json` - Facebook optimized (720p, MP4)
- `video-to-video-instagram.json` - Instagram optimized (1080x1080 square, MP4)
- `audio-to-audio.json` - convert audio to different audio format/codec (default)

### Extraction jobs
These jobs extract or isolate audio/video components.

- `video-to-audio-all.json` - extract all audio from video (default)
- `video-to-audio-vocals.json` - extract vocals track from video (assumes track 1)
- `video-to-audio-instrumental.json` - extract instrumental track from video (assumes track 2)
- `video-to-audio-left-channel.json` - extract left audio channel only from video
- `video-to-audio-right-channel.json` - extract right audio channel only from video
- `audio-to-audio-all.json` - preserve the full audio input
- `audio-to-audio-vocals.json` - extract vocals from audio (assumes track 1)
- `audio-to-audio-instrumental.json` - extract instrumental from audio (assumes track 2)
- `audio-to-audio-left-channel.json` - extract left audio channel only from audio
- `audio-to-audio-right-channel.json` - extract right audio channel only from audio

## Presets

For `video-to-video` jobs, you can use presets optimized for specific platforms:

- `youtube-high`: 1080p, high quality for YouTube uploads
- `youtube-medium`: 720p, balanced quality for YouTube
- `youtube-low`: 480p, lower quality for faster uploads
- `facebook`: 720p, optimized for Facebook sharing
- `instagram`: 1080x1080 square format, optimized for Instagram

For `video-to-audio` jobs, you can extract specific audio components:

- `all`: Extract complete audio track (default)
- `vocals`: Extract vocals (assumes vocals are on audio track 1)
- `instrumental`: Extract instrumental (assumes instrumental is on audio track 2)
- `left-channel`: Extract left stereo channel only
- `right-channel`: Extract right stereo channel only

For `audio-to-audio` jobs, you can similarly select audio extraction presets:

- `all`: Preserve the full audio input
- `vocals`: Extract vocals from track 1
- `instrumental`: Extract instrumental from track 2
- `left-channel`: Extract left stereo channel only
- `right-channel`: Extract right stereo channel only

**Note**: When running jobs on AWS, channel extraction only isolates left/right stereo channels and is not AI-driven separation. However, when using the `--local` flag, the `vocals` and `instrumental` presets will leverage **Demucs** for true AI-based source separation natively on your machine!

All presets use AAC audio and MP4 container by default, with normalization applied.
## Usage

```bash
python main.py --job-type video-to-video --preset youtube-high --input-folder /path/to/videos
```

### List available templates and presets

```bash
python main.py --list-templates
python main.py --list-presets
```

### Run the interactive wizard

```bash
python main.py --interactive
```

### Extract specific audio components

```bash
python main.py --job-type video-to-audio --preset vocals --input-files song.mp4
python main.py --job-type video-to-audio --preset instrumental --input-files song.mp4
python main.py --job-type video-to-audio --preset left-channel --input-files song.mp4
```

### Audio-to-audio presets

```bash
python main.py --job-type audio-to-audio --preset all --input-files song.mp3
python main.py --job-type audio-to-audio --preset vocals --input-files song.mp3
python main.py --job-type audio-to-audio --preset instrumental --input-files song.mp3
python main.py --job-type audio-to-audio --preset right-channel --input-files song.mp3
```

### Specify destination folder

```bash
python main.py --job-type video-to-video --preset youtube-high --input-folder /path/to/videos --dest-folder /path/to/output
```

### Specify output settings

```bash
python main.py --job-type video-to-video --input-folder /tmp/videos --output-container MOV --output-video-codec H_265 --output-bitrate 5000000
```

## Input selection behavior

- `--input-files` takes precedence if provided
- Otherwise `--input-folder` is used with `--input-filter` (defaults based on job type if not specified)
- Default filters per job type:
  - video-to-video: `*.mov`
  - video-to-audio: `*.mov`
  - audio-to-audio: `*.mp3`

## Output settings

You can override output settings from the template:

- `--output-container` - container format (MP4, MOV, etc.)
- `--output-video-codec` - video codec (H_264, H_265, etc.)
- `--output-audio-codec` - audio codec (AAC, MP3, etc.)
- `--output-bitrate` - bitrate in bits per second (applied to video or audio depending on job type)

## Notes

- The script creates a temporary S3 bucket for each run and deletes it when finished.
- Outputs are downloaded from the bucket `output/` prefix into `DEST_FOLDER`.
- If multiple input files share the same name, the script uploads duplicate names using numbered suffixes.

## Extending the project

- Add new job types and corresponding templates to `templates/`
- Extend `main.py` to support additional MediaConvert output group types
- Add more output setting overrides
- Add AWS authentication or environment-based configuration handling
- Add unit tests for template loading and input resolution

## Local Processing with Docker

For cost-free local processing of supported jobs, you can bypass AWS MediaConvert entirely. We provide a Docker implementation that includes FFmpeg, SoX, and Demucs for video/audio processing and true AI source separation.

### Build the Docker Image

Before running local jobs, you must build the image once:
```bash
docker build -t mediaconvert-local .
```

### Run Local Jobs

Simply add the `--local` flag to any standard command. The CLI will automatically spawn a Docker container and mount the necessary input and output directories:

```bash
python main.py --local --job-type video-to-video --preset youtube-high --input-folder /path/to/videos --dest-folder /path/to/output
```

### Supported Local Jobs

- **video-to-video**: Basic transcoding with FFmpeg (presets: youtube-high, youtube-medium, youtube-low, facebook, instagram).
- **video-to-audio**: Audio extraction (presets: all, left-channel, right-channel with FFmpeg; vocals, instrumental with Demucs).
- **audio-to-audio**: Audio conversion (presets: all, left-channel, right-channel with SoX; vocals, instrumental with Demucs).
