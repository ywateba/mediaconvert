import pytest
import json
from mediaconvert.templates import (
    load_job_template,
    apply_output_settings,
    set_job_input_and_destination,
    list_templates,
    list_presets,
)
from mediaconvert.settings import JOB_TYPES

def test_load_job_template_invalid_type():
    with pytest.raises(ValueError, match="Invalid job type"):
        load_job_template("invalid-type")

def test_load_job_template_invalid_preset():
    with pytest.raises(ValueError, match="Invalid preset"):
        load_job_template(JOB_TYPES[0], "invalid-preset")

def test_load_job_template_missing_file(mocker):
    mock_dir = mocker.MagicMock()
    mock_dir.glob.return_value = []
    mock_dir.__truediv__.return_value = mocker.MagicMock(exists=lambda: False)
    mocker.patch('mediaconvert.templates.TEMPLATES_DIR', new=mock_dir)
    
    with pytest.raises(FileNotFoundError, match="not found"):
        load_job_template(JOB_TYPES[0])

def test_load_job_template_success(mocker):
    mock_dir = mocker.MagicMock()
    mock_path = mocker.MagicMock()
    mock_path.exists.return_value = True
    
    mock_file = mocker.MagicMock()
    mock_file.__enter__.return_value.read.return_value = '{"test": "data"}'
    mock_path.open.return_value = mock_file
    
    mock_dir.__truediv__.return_value = mock_path
    mocker.patch('mediaconvert.templates.TEMPLATES_DIR', new=mock_dir)
    mocker.patch('mediaconvert.templates.json.load', return_value={"test": "data"})
    
    result = load_job_template(JOB_TYPES[0])
    assert result == {"test": "data"}


def test_apply_output_settings():
    settings = {
        'OutputGroups': [{
            'Outputs': [{
                'ContainerSettings': {'Container': 'MP4'},
                'VideoDescription': {'CodecSettings': {'Codec': 'H_264', 'H264Settings': {'MaxBitrate': 1000}}},
                'AudioDescriptions': [{'CodecSettings': {'Codec': 'AAC', 'AacSettings': {'Bitrate': 128000}}}]
            }]
        }]
    }
    
    output_settings = {
        'container': 'mov',
        'video_codec': 'h_265',
        'audio_codec': 'mp3',
        'bitrate': 5000000
    }
    
    apply_output_settings(settings, output_settings)
    
    output = settings['OutputGroups'][0]['Outputs'][0]
    assert output['ContainerSettings']['Container'] == 'MOV'
    assert output['VideoDescription']['CodecSettings']['Codec'] == 'H_265'
    assert output['VideoDescription']['CodecSettings']['H264Settings']['MaxBitrate'] == 5000000
    assert output['AudioDescriptions'][0]['CodecSettings']['Codec'] == 'MP3'
    assert output['AudioDescriptions'][0]['CodecSettings']['AacSettings']['Bitrate'] == 5000000


def test_set_job_input_and_destination():
    settings = {
        'Inputs': [{'FileInput': 'old_input'}],
        'OutputGroups': [{
            'OutputGroupSettings': {
                'FileGroupSettings': {'Destination': 'old_dest'}
            }
        }]
    }
    
    set_job_input_and_destination(settings, 's3://new/input.mp4', 's3://new/dest/')
    
    assert settings['Inputs'][0]['FileInput'] == 's3://new/input.mp4'
    assert settings['OutputGroups'][0]['OutputGroupSettings']['FileGroupSettings']['Destination'] == 's3://new/dest/'


def test_list_templates(mocker):
    mock_dir = mocker.MagicMock()
    mock_path1 = mocker.MagicMock()
    mock_path1.stem = "template1"
    mock_path2 = mocker.MagicMock()
    mock_path2.stem = "template2"
    
    mock_dir.glob.return_value = [mock_path2, mock_path1]
    mocker.patch('mediaconvert.templates.TEMPLATES_DIR', new=mock_dir)
    
    assert list_templates() == ["template1", "template2"]


def test_list_presets():
    presets = list_presets()
    assert isinstance(presets, dict)
    for job_type in JOB_TYPES:
        assert job_type in presets
