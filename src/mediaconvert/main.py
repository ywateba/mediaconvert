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

    config = {
        "job_type": args.job_type,
        "preset": args.preset,
        "input_folder": args.input_folder,
        "input_filter": args.input_filter,
        "input_files": args.input_files,
        "dest_folder": args.dest_folder,
        "output_settings": None,
        "watermark": getattr(args, "watermark", None),
        "generate_thumbnail": getattr(args, "thumbnail", False),
        "transcribe": getattr(args, "transcribe", False),
        "language": getattr(args, "language", "en"),
    }

    if args.interactive:
        config = interactive_job_config()
    else:
        output_settings = {}
        if args.output_container:
            output_settings["container"] = args.output_container
        if args.output_video_codec:
            output_settings["video_codec"] = args.output_video_codec
        if args.output_audio_codec:
            output_settings["audio_codec"] = args.output_audio_codec
        if args.output_bitrate:
            output_settings["bitrate"] = args.output_bitrate
        config["output_settings"] = output_settings or None

    if getattr(args, "local", False):
        local_config = {k: v for k, v in config.items() if k not in ("watermark", "generate_thumbnail", "transcribe", "language")}
        run_local_pipeline(
            **local_config,
            use_gpu=getattr(args, "gpu", False),
            watermark=config.get("watermark"),
            generate_thumbnail=config.get("generate_thumbnail", False),
            transcribe=config.get("transcribe", False),
            language=config.get("language", "en"),
            whisper_model=getattr(args, "whisper_model", "base"),
        )
    else:
        run_ad_hoc_pipeline(**config)


if __name__ == "__main__":
    main()
