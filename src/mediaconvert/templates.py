import json
from pathlib import Path
from mediaconvert.settings import TEMPLATES_DIR, JOB_TYPES, PRESETS


def load_job_template(job_type: str, preset: str | None = None) -> dict:
    if job_type not in JOB_TYPES:
        raise ValueError(f"Invalid job type '{job_type}'. Supported types: {', '.join(JOB_TYPES)}")

    if preset:
        if job_type not in PRESETS or preset not in PRESETS[job_type]:
            available_presets = PRESETS.get(job_type, [])
            raise ValueError(
                f"Invalid preset '{preset}' for job type '{job_type}'. Available presets: {', '.join(available_presets)}"
            )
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
    if 'OutputGroups' not in settings or not settings['OutputGroups']:
        return

    output_group = settings['OutputGroups'][0]
    output = output_group.get('Outputs', [{}])[0] if output_group.get('Outputs') else {}

    if 'container' in output_settings and 'ContainerSettings' in output:
        output['ContainerSettings']['Container'] = output_settings['container'].upper()

    if 'video_codec' in output_settings and 'VideoDescription' in output:
        vd = output['VideoDescription']
        if 'CodecSettings' in vd:
            vd['CodecSettings']['Codec'] = output_settings['video_codec'].upper()

    if 'audio_codec' in output_settings and 'AudioDescriptions' in output:
        ad = output['AudioDescriptions'][0] if output['AudioDescriptions'] else {}
        if 'CodecSettings' in ad:
            ad['CodecSettings']['Codec'] = output_settings['audio_codec'].upper()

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
        for group_key in [
            'FileGroupSettings',
            'HlsGroupSettings',
            'DashIsoGroupSettings',
            'CmafGroupSettings',
            'MsSmoothGroupSettings',
        ]:
            if group_key in og_settings:
                og_settings[group_key]['Destination'] = destination


def list_templates() -> list[str]:
    return sorted(p.stem for p in TEMPLATES_DIR.glob('*.json'))


def list_presets() -> dict[str, list[str]]:
    return {job_type: PRESETS.get(job_type, []) for job_type in JOB_TYPES}
