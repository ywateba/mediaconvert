# MediaConvert Job Launcher

This project is a simple AWS MediaConvert job launcher that uploads local input files to a temporary S3 bucket, starts MediaConvert jobs using JSON templates, waits for completion, downloads outputs, and cleans up the temporary bucket.

## Features

- Template-driven MediaConvert job settings based on job type
- Support for different job types: video-to-video, video-to-audio, audio-to-audio
- Configurable input selection:
  - folder path + glob filter
  - explicit file paths list
- CLI support for specifying job types, templates, input sources, and output settings
- Automatic temporary bucket creation and cleanup
- Download of output assets from S3 to a local destination folder

## Project Structure

- `main.py` - main application logic and CLI entrypoint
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

Job settings are read from JSON files in the `templates/` folder based on the job type and optional preset:

- `video-to-video.json` - convert video to different video format/codec (default)
- `video-to-video-youtube-high.json` - YouTube high quality (1080p, high bitrate)
- `video-to-video-youtube-medium.json` - YouTube medium quality (720p, medium bitrate)
- `video-to-video-youtube-low.json` - YouTube low quality (480p, lower bitrate)
- `video-to-video-facebook.json` - Facebook optimized (720p, MP4)
- `video-to-video-instagram.json` - Instagram optimized (1080x1080 square, MP4)
- `video-to-audio.json` - extract audio track from video
- `audio-to-audio.json` - convert audio to different format/codec

## Presets

For `video-to-video` jobs, you can use presets optimized for specific platforms:

- `youtube-high`: 1080p, high quality for YouTube uploads
- `youtube-medium`: 720p, balanced quality for YouTube
- `youtube-low`: 480p, lower quality for faster uploads
- `facebook`: 720p, optimized for Facebook sharing
- `instagram`: 1080x1080 square format, optimized for Instagram

All presets use MP4 container with H.264 video codec and AAC audio with appropriate normalization.

## Usage

```bash
python main.py --job-type video-to-video --preset youtube-high --input-folder /path/to/videos
```

### List available templates

```bash
python main.py --list-templates
```

### Use presets for platform optimization

```bash
python main.py --job-type video-to-video --preset youtube-high --input-folder /videos
python main.py --job-type video-to-video --preset facebook --input-files video.mov
python main.py --job-type video-to-video --preset instagram --input-folder /videos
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
