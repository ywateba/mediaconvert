import sys

from cli import parse_args, print_presets, print_templates
from inputs import interactive_job_config
from pipeline import run_ad_hoc_pipeline


def main():
    args = parse_args()

    if args.list_templates:
        print_templates()
        sys.exit(0)

    if args.list_presets:
        print_presets()
        sys.exit(0)

    config = {
        'job_type': args.job_type,
        'preset': args.preset,
        'input_folder': args.input_folder,
        'input_filter': args.input_filter,
        'input_files': args.input_files,
        'dest_folder': args.dest_folder,
        'output_settings': None,
    }

    if args.interactive:
        config = interactive_job_config()
    else:
        output_settings = {}
        if args.output_container:
            output_settings['container'] = args.output_container
        if args.output_video_codec:
            output_settings['video_codec'] = args.output_video_codec
        if args.output_audio_codec:
            output_settings['audio_codec'] = args.output_audio_codec
        if args.output_bitrate:
            output_settings['bitrate'] = args.output_bitrate
        config['output_settings'] = output_settings or None

    run_ad_hoc_pipeline(**config)


if __name__ == '__main__':
    main()
