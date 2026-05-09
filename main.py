import argparse
import boto3
import copy
import json
import os
import time
import uuid
from pathlib import Path

# Configuration
PROFILE_NAME = 'personal'
SOURCE_FOLDER = '/home/arywatt/Downloads/test02'
DEST_FOLDER = '/home/arywatt/Downloads/output_02'
REGION = 'us-east-1'
# You still need the Role ARN from your CDK deployment
ROLE_ARN = 'arn:aws:iam::470769016866:role/MediaConvertRole-CLI'

TEMPLATES_DIR = Path(__file__).resolve().parent / 'templates'
DEFAULT_JOB_TYPE = 'video-to-video'
JOB_TYPES = ['video-to-video', 'video-to-audio', 'audio-to-audio']
DEFAULT_FILTERS = {
    'video-to-video': '*.mov',
    'video-to-audio': '*.mov',
    'audio-to-audio': '*.mp3',
}
PRESETS = {
    'video-to-video': ['youtube-high', 'youtube-medium', 'youtube-low', 'facebook', 'instagram'],
    'video-to-audio': ['all', 'vocals', 'instrumental', 'left-channel', 'right-channel'],
    'audio-to-audio': ['all', 'vocals', 'instrumental', 'left-channel', 'right-channel'],
}

JOB_CATEGORIES = {
    'conversion': ['video-to-video', 'audio-to-audio'],
    'extraction': ['video-to-audio', 'audio-to-audio'],
}

session = boto3.Session(profile_name=PROFILE_NAME)
s3_resource = session.resource('s3')
s3_client = session.client('s3')
mc_client = session.client('mediaconvert', region_name=REGION)

# Get MediaConvert endpoint
endpoints = mc_client.describe_endpoints()
mc_url = endpoints['Endpoints'][0]['Url']
mc_client = session.client('mediaconvert', region_name=REGION, endpoint_url=mc_url)


def load_job_template(job_type: str, preset: str | None = None) -> dict:
    if job_type not in JOB_TYPES:
        raise ValueError(f"Invalid job type '{job_type}'. Supported types: {', '.join(JOB_TYPES)}")
    
    if preset:
        if job_type not in PRESETS or preset not in PRESETS[job_type]:
            available_presets = PRESETS.get(job_type, [])
            raise ValueError(f"Invalid preset '{preset}' for job type '{job_type}'. Available presets: {', '.join(available_presets)}")
        template_name = f"{job_type}-{preset}"
    else:
        template_name = job_type
    
    template_file = TEMPLATES_DIR / f"{template_name}.json"
    if not template_file.exists():
        available = sorted(p.stem for p in TEMPLATES_DIR.glob('*.json'))
        raise FileNotFoundError(
            f"Template '{template_name}' not found in {TEMPLATES_DIR}. "
            f"Available templates: {', '.join(available)}."
        )

    with template_file.open('r', encoding='utf-8') as fh:
        return json.load(fh)


def apply_output_settings(settings: dict, output_settings: dict) -> None:
    """Apply user-specified output settings to the job template."""
    if 'OutputGroups' not in settings or not settings['OutputGroups']:
        return
    
    output_group = settings['OutputGroups'][0]
    output = output_group.get('Outputs', [{}])[0] if output_group.get('Outputs') else {}
    
    # Apply container
    if 'container' in output_settings and 'ContainerSettings' in output:
        output['ContainerSettings']['Container'] = output_settings['container'].upper()
    
    # Apply video codec if present
    if 'video_codec' in output_settings and 'VideoDescription' in output:
        vd = output['VideoDescription']
        if 'CodecSettings' in vd:
            vd['CodecSettings']['Codec'] = output_settings['video_codec'].upper()
    
    # Apply audio codec if present
    if 'audio_codec' in output_settings and 'AudioDescriptions' in output:
        ad = output['AudioDescriptions'][0] if output['AudioDescriptions'] else {}
        if 'CodecSettings' in ad:
            ad['CodecSettings']['Codec'] = output_settings['audio_codec'].upper()
    
    # Apply bitrate if present
    if 'bitrate' in output_settings:
        if 'VideoDescription' in output and 'CodecSettings' in output['VideoDescription']:
            vd_cs = output['VideoDescription']['CodecSettings']
            if 'H264Settings' in vd_cs:
                vd_cs['H264Settings']['MaxBitrate'] = output_settings['bitrate']
        if 'AudioDescriptions' in output:
            ad = output['AudioDescriptions'][0] if output['AudioDescriptions'] else {}
            if 'CodecSettings' in ad and 'AacSettings' in ad['CodecSettings']:
                ad['CodecSettings']['AacSettings']['Bitrate'] = output_settings['bitrate']


def set_job_input_and_destination(settings: dict, file_input: str, destination: str) -> None:
    if 'Inputs' in settings and settings['Inputs']:
        settings['Inputs'][0]['FileInput'] = file_input

    for output_group in settings.get('OutputGroups', []):
        og_settings = output_group.get('OutputGroupSettings', {})
        if 'FileGroupSettings' in og_settings:
            og_settings['FileGroupSettings']['Destination'] = destination
        if 'HlsGroupSettings' in og_settings:
            og_settings['HlsGroupSettings']['Destination'] = destination
        if 'DashIsoGroupSettings' in og_settings:
            og_settings['DashIsoGroupSettings']['Destination'] = destination
        if 'CmafGroupSettings' in og_settings:
            og_settings['CmafGroupSettings']['Destination'] = destination
        if 'MsSmoothGroupSettings' in og_settings:
            og_settings['MsSmoothGroupSettings']['Destination'] = destination


def list_templates() -> list[str]:
    return sorted(p.stem for p in TEMPLATES_DIR.glob('*.json'))


def list_presets() -> dict[str, list[str]]:
    return {job_type: PRESETS.get(job_type, []) for job_type in JOB_TYPES}


def resolve_input_files(
    input_folder: str | None,
    input_filter: str,
    input_files: list[str] | None,
) -> list[Path]:
    if input_files:
        paths = [Path(p) for p in input_files]
        missing = [str(p) for p in paths if not p.exists()]
        if missing:
            raise FileNotFoundError(f"The following input files were not found: {', '.join(missing)}")
        return [p for p in paths if p.is_file()]

    folder = Path(input_folder) if input_folder else Path(SOURCE_FOLDER)
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError(
            f"Input folder '{folder}' does not exist or is not a directory."
        )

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


def run_ad_hoc_pipeline(
    job_type: str = DEFAULT_JOB_TYPE,
    preset: str | None = None,
    input_folder: str | None = None,
    input_filter: str | None = None,
    input_files: list[str] | None = None,
    output_settings: dict | None = None,
):
    template_settings = load_job_template(job_type, preset)
    
    if output_settings:
        apply_output_settings(template_settings, output_settings)

    if input_filter is None:
        input_filter = DEFAULT_FILTERS.get(job_type, '*.mov')

    files_to_process = resolve_input_files(input_folder, input_filter, input_files)
    if not files_to_process:
        raise ValueError('No input files found for processing.')

    unique_id = str(uuid.uuid4())[:8]
    bucket_name = f"aryland-temp-convert-{unique_id}"

    print(f"--- Creating Ad-hoc Bucket: {bucket_name} ---")
    s3_client.create_bucket(Bucket=bucket_name)

    try:
        job_ids = []
        seen_names: dict[str, int] = {}
        for file_path in files_to_process:
            print(f"Uploading {file_path}...")
            upload_key = get_upload_key(file_path, seen_names)
            s3_client.upload_file(str(file_path), bucket_name, upload_key)

            job_settings = copy.deepcopy(template_settings)
            set_job_input_and_destination(
                job_settings,
                f"s3://{bucket_name}/{upload_key}",
                f"s3://{bucket_name}/output/",
            )

            response = mc_client.create_job(Role=ROLE_ARN, Settings=job_settings)
            job_ids.append(response['Job']['Id'])

        print("Waiting for transcoding to complete...")
        while job_ids:
            for jid in job_ids[:]:
                status = mc_client.get_job(Id=jid)['Job']['Status']
                if status == 'COMPLETE':
                    job_ids.remove(jid)
                elif status == 'ERROR':
                    print(f"Job {jid} failed.")
                    job_ids.remove(jid)
            if job_ids:
                time.sleep(10)

        print("Downloading results...")
        response = s3_client.list_objects_v2(Bucket=bucket_name, Prefix='output/')
        if 'Contents' in response:
            for obj in response['Contents']:
                if obj['Key'].endswith('.mp4'):
                    local_path = os.path.join(DEST_FOLDER, os.path.basename(obj['Key']))
                    s3_client.download_file(bucket_name, obj['Key'], local_path)

    finally:
        print(f"--- Destroying Ad-hoc Bucket: {bucket_name} ---")
        bucket = s3_resource.Bucket(bucket_name)
        bucket.objects.all().delete()
        bucket.delete()
        print("Cleanup complete.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Run AWS MediaConvert jobs using JSON templates.')
    parser.add_argument('--job-type', default=DEFAULT_JOB_TYPE, choices=JOB_TYPES, help='Type of conversion job')
    parser.add_argument('--preset', help='Preset for the job type (e.g., youtube-high for video-to-video)')
    parser.add_argument('--input-folder', help='Folder path containing input files')
    parser.add_argument('--input-filter', help='Glob filter for files in the input folder (defaults based on job type)')
    parser.add_argument('--input-files', nargs='+', help='One or more explicit input file paths')
    parser.add_argument('--output-container', help='Output container format (e.g., MP4, MOV)')
    parser.add_argument('--output-video-codec', help='Output video codec (e.g., H_264, H_265)')
    parser.add_argument('--output-audio-codec', help='Output audio codec (e.g., AAC, MP3)')
    parser.add_argument('--output-bitrate', type=int, help='Output bitrate in bits per second')
    parser.add_argument('--list-templates', action='store_true', help='List available templates and exit')
    parser.add_argument('--list-presets', action='store_true', help='List available presets grouped by job type and exit')
    args = parser.parse_args()

    if args.list_presets:
        presets = list_presets()
        print('Available presets by job type:')
        for job_type in JOB_TYPES:
            category_names = [cat for cat, types in JOB_CATEGORIES.items() if job_type in types]
            category_label = f" ({', '.join(category_names)})" if category_names else ''
            print(f'  {job_type}{category_label}:')
            for preset in presets.get(job_type, []):
                print(f'    - {preset}')
        raise SystemExit(0)

    if args.list_templates:
        available = list_templates()
        print('Available templates:')
        for name in available:
            print(f'  - {name}')
        raise SystemExit(0)

    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    if not os.path.exists(DEST_FOLDER):
        os.makedirs(DEST_FOLDER)

    output_settings = {}
    if args.output_container:
        output_settings['container'] = args.output_container
    if args.output_video_codec:
        output_settings['video_codec'] = args.output_video_codec
    if args.output_audio_codec:
        output_settings['audio_codec'] = args.output_audio_codec
    if args.output_bitrate:
        output_settings['bitrate'] = args.output_bitrate

    run_ad_hoc_pipeline(
        job_type=args.job_type,
        preset=args.preset,
        input_folder=args.input_folder,
        input_filter=args.input_filter,
        input_files=args.input_files,
        output_settings=output_settings or None,
    )
