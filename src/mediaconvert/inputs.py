from pathlib import Path
from mediaconvert.settings import (
    DEFAULT_DEST_FOLDER,
    DEFAULT_FILTERS,
    DEFAULT_JOB_TYPE,
    DEFAULT_SOURCE_FOLDER,
    JOB_CATEGORIES,
    JOB_TYPES,
    PRESETS,
)


def ask_choice(prompt: str, options: list[str], default: str | None = None) -> str:
    print(f"\n{prompt}")
    for index, option in enumerate(options, start=1):
        print(f"  {index}. {option}")

    if default and default in options:
        default_index = options.index(default) + 1
        prompt_text = f"Choose an option [default {default_index}]: "
    else:
        prompt_text = "Choose an option: "

    while True:
        choice = input(prompt_text).strip()
        if not choice and default:
            return default
        if choice.isdigit():
            index = int(choice)
            if 1 <= index <= len(options):
                return options[index - 1]
        elif choice in options:
            return choice
        print(f"Please enter a number from 1 to {len(options)}, or one of: {', '.join(options)}")


def ask_text(prompt: str, default: str | None = None) -> str:
    default_text = f" [{default}]" if default else ''
    value = input(f"{prompt}{default_text}: ").strip()
    return value if value else (default or '')


def interactive_job_config() -> dict:
    print("\n--- MediaConvert Interactive Job Wizard ---")
    category_labels = {
        job: ', '.join(cat for cat, types in JOB_CATEGORIES.items() if job in types)
        for job in JOB_TYPES
    }
    job_options = [f"{job} ({category_labels[job]})" for job in JOB_TYPES]
    default_option = f"{DEFAULT_JOB_TYPE} ({category_labels[DEFAULT_JOB_TYPE]})"
    job_choice = ask_choice("Select the kind of job to run:", job_options, default=default_option)
    job_type = job_choice.split(' ')[0]

    preset_options = PRESETS.get(job_type, [])
    preset = None
    if preset_options:
        preset_choice = ask_choice(
            "Select a preset or choose 'none' to use the base template:",
            preset_options + ['none'],
            default='none',
        )
        if preset_choice != 'none':
            preset = preset_choice

    input_mode = ask_choice("Select input mode:", ['folder', 'files'], default='folder')
    input_folder = None
    input_filter = ''
    input_files: list[str] | None = None

    if input_mode == 'folder':
        input_folder = ask_text('Enter input folder path', default=DEFAULT_SOURCE_FOLDER)
        input_filter = ask_text('Enter glob filter for input files', default=DEFAULT_FILTERS.get(job_type, '*'))
    else:
        file_list = ask_text('Enter input file paths separated by commas')
        input_files = [Path(p.strip()).expanduser().as_posix() for p in file_list.split(',') if p.strip()]

    dest_folder = ask_text('Enter local destination folder for output files', default=DEFAULT_DEST_FOLDER)

    output_settings: dict[str, str | int] = {}
    if ask_choice('Would you like to override output format/codec/bitrate?', ['yes', 'no'], default='no') == 'yes':
        container = ask_text('Output container (e.g. MP4, MOV)')
        if container:
            output_settings['container'] = container
        video_codec = ask_text('Output video codec (e.g. H_264, H_265)')
        if video_codec:
            output_settings['video_codec'] = video_codec
        audio_codec = ask_text('Output audio codec (e.g. AAC, MP3)')
        if audio_codec:
            output_settings['audio_codec'] = audio_codec
        bitrate_text = ask_text('Output bitrate in bits per second (leave blank to keep template)')
        if bitrate_text.isdigit():
            output_settings['bitrate'] = int(bitrate_text)

    return {
        'job_type': job_type,
        'preset': preset,
        'input_folder': input_folder,
        'input_filter': input_filter,
        'input_files': input_files,
        'dest_folder': dest_folder,
        'output_settings': output_settings or None,
    }


def resolve_input_files(
    input_folder: str | None,
    input_filter: str,
    input_files: list[str] | None,
) -> list[Path]:
    if input_files:
        paths = []
        base_dir = Path(input_folder) if input_folder else None
        
        for p in input_files:
            path = Path(p)
            # If the path is relative and we have a base_dir, join it
            if not path.is_absolute() and base_dir:
                path = base_dir / path
            paths.append(path)

        missing = [str(p) for p in paths if not p.exists()]
        if missing:
            raise FileNotFoundError(f"The following input files were not found: {', '.join(missing)}")
        return [p for p in paths if p.is_file()]

    folder = Path(input_folder) if input_folder else Path(DEFAULT_SOURCE_FOLDER)
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError(f"Input folder '{folder}' does not exist or is not a directory.")

    pattern = input_filter
    if '**' in pattern:
        glob_pattern = pattern.replace('**/', '')
        files = sorted(folder.rglob(glob_pattern))
    else:
        files = sorted(folder.glob(pattern))

    return [p for p in files if p.is_file()]


def get_upload_key(file_path: Path, seen_names: dict[str, int]) -> str:
    name = file_path.name
    count = seen_names.get(name, 0)
    seen_names[name] = count + 1
    if count:
        name = f"{file_path.stem}_{count}{file_path.suffix}"
    return f"input/{name}"
