import argparse
from mediaconvert.settings import DEFAULT_JOB_TYPE, JOB_CATEGORIES, JOB_TYPES
from mediaconvert.templates import list_templates, list_presets


def parse_args():
    parser = argparse.ArgumentParser(description='Run AWS MediaConvert jobs using JSON templates.')
    parser.add_argument('--job-type', default=DEFAULT_JOB_TYPE, choices=JOB_TYPES, help='Type of conversion job')
    parser.add_argument('--preset', help='Preset for the job type (e.g., youtube-high for video-to-video)')
    parser.add_argument('--input-folder', help='Folder path containing input files')
    parser.add_argument('--input-filter', help='Glob filter for files in the input folder (defaults based on job type)')
    parser.add_argument('--input-files', nargs='+', help='One or more explicit input file paths')
    parser.add_argument('--dest-folder', help='Local destination folder for downloaded outputs')
    parser.add_argument('--output-container', help='Output container format (e.g., MP4, MOV)')
    parser.add_argument('--output-video-codec', help='Output video codec (e.g. H_264, H_265)')
    parser.add_argument('--output-audio-codec', help='Output audio codec (e.g. AAC, MP3)')
    parser.add_argument('--output-bitrate', type=int, help='Output bitrate in bits per second')

    # Execution mode flags
    parser.add_argument('--config', help='Path to a JSON file containing job configuration parameters')
    parser.add_argument('--interactive', action='store_true', help='Run the interactive wizard')
    parser.add_argument('--local', action='store_true', help='Run the job locally using Docker instead of AWS MediaConvert')
    parser.add_argument('--gpu', action='store_true', help='Enable GPU acceleration for local Docker jobs (requires NVIDIA Docker runtime)')

    # Optional enhancement flags
    parser.add_argument('--watermark', help='Path to a watermark image file (PNG) to overlay on video outputs (optional)')
    parser.add_argument('--thumbnail', action='store_true', help='Generate a thumbnail image for video outputs')
    parser.add_argument('--transcribe', action='store_true', help='Transcribe audio output to text after job completes')
    parser.add_argument('--language', default='en', help='Language code for transcription (e.g. en, fr, es). Default: en')
    parser.add_argument('--whisper-model', default='base', dest='whisper_model',
                        help='Whisper model size for local transcription: tiny, base, small, medium, large. Default: base')
    parser.add_argument('--transcriber', default='whisper', choices=['whisper', 'mms'],
                        help='Transcription engine to use: whisper or mms. Default: whisper')
    parser.add_argument('--mms-model', default='facebook/mms-1b-all', dest='mms_model',
                        help='MMS model ID for local transcription (e.g. facebook/mms-1b-all). Default: facebook/mms-1b-all')

    # Informational flags
    parser.add_argument('--list-templates', action='store_true', help='List available templates and exit')
    parser.add_argument('--list-presets', action='store_true', help='List available presets grouped by job type and exit')
    return parser.parse_args()


def print_templates():
    print('Available templates:')
    for name in list_templates():
        print(f'  - {name}')


def print_presets():
    print('Available presets by job type:')
    for job_type in JOB_TYPES:
        category_names = [cat for cat, types in JOB_CATEGORIES.items() if job_type in types]
        category_label = f" ({', '.join(category_names)})" if category_names else ''
        print(f'  {job_type}{category_label}:')
        for preset in list_presets().get(job_type, []):
            print(f'    - {preset}')
