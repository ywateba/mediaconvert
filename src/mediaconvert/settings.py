from pathlib import Path

PROFILE_NAME = 'personal'
REGION = 'us-east-1'
ROLE_ARN = 'arn:aws:iam::470769016866:role/MediaConvertRole-CLI'

TEMPLATES_DIR = Path(__file__).resolve().parent / 'templates'
DEFAULT_SOURCE_FOLDER = '/home/arywatt/Downloads/test02'
DEFAULT_DEST_FOLDER = '/home/arywatt/Downloads/output_02'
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
