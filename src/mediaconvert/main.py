import json
import sys

from mediaconvert.cli import parse_args, print_presets, print_templates
from mediaconvert.inputs import interactive_job_config
from mediaconvert.local_jobs import run_local_pipeline
from mediaconvert.pipeline import run_ad_hoc_pipeline


def main():
    args = parse_args()

    if args.list_templates:
        print_templates()
        sys.exit(0)

    if args.list_presets:
        print_presets()
        sys.exit(0)

    # Build base config from CLI args (only include non-None values to allow JSON overrides)
    config = {
        "job_type": args.job_type,
        "preset": args.preset,
        "input_folder": args.input_folder,
        "input_filter": args.input_filter,
        "input_files": args.input_files,
        "dest_folder": args.dest_folder,
        "watermark": args.watermark,
        "thumbnail": args.thumbnail,
        "transcribe": args.transcribe,
        "language": args.language,
        "local": args.local,
        "gpu": args.gpu,
        "whisper_model": args.whisper_model,
        "transcriber": args.transcriber,
        "mms_model": args.mms_model,
        "output_settings": None,
    }

    # Load from JSON if provided
    if args.config:
        try:
            with open(args.config, "r") as f:
                file_config = json.load(f)
                config.update(file_config)
        except Exception as e:
            print(f"Error loading config file: {e}")
            sys.exit(1)

    # Override with interactive wizard if requested
    if args.interactive:
        config.update(interactive_job_config())
    else:
        # Build output settings from CLI if not already set by JSON
        if config.get("output_settings") is None:
            output_settings = {}
            if args.output_container:
                output_settings["container"] = args.output_container
            if args.output_video_codec:
                output_settings["video_codec"] = args.output_video_codec
            if args.output_audio_codec:
                output_settings["audio_codec"] = args.output_audio_codec
            if args.output_bitrate:
                output_settings["bitrate"] = args.output_bitrate
            if output_settings:
                config["output_settings"] = output_settings

    # Extract parameters for pipeline calls
    watermark = config.get("watermark")
    generate_thumbnail = config.get("thumbnail", False)
    transcribe = config.get("transcribe", False)
    language = config.get("language", "en")
    use_gpu = config.get("gpu", False)
    whisper_model = config.get("whisper_model", "base")
    transcriber = config.get("transcriber", "whisper")
    mms_model = config.get("mms_model", "facebook/mms-1b-all")
    is_local = config.get("local", False)

    # Pipeline keys to pass as **kwargs (excluding the ones handled above)
    pipeline_keys = ["job_type", "preset", "input_folder", "input_filter", "input_files", "dest_folder", "output_settings"]
    pipeline_config = {k: config[k] for k in pipeline_keys if k in config}

    if is_local:
        run_local_pipeline(
            **pipeline_config,
            use_gpu=use_gpu,
            watermark=watermark,
            generate_thumbnail=generate_thumbnail,
            transcribe=transcribe,
            language=language,
            whisper_model=whisper_model,
            transcriber=transcriber,
            mms_model=mms_model,
        )
    else:
        run_ad_hoc_pipeline(
            **pipeline_config,
            watermark=watermark,
            generate_thumbnail=generate_thumbnail,
            transcribe=transcribe,
            language=language,
        )


if __name__ == "__main__":
    main()
