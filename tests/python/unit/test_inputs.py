import pytest
from pathlib import Path
from unittest.mock import patch
from mediaconvert.inputs import (
    ask_choice,
    ask_text,
    interactive_job_config,
    resolve_input_files,
    get_upload_key,
)
from mediaconvert.settings import JOB_TYPES, PRESETS

def test_ask_choice_valid_input(mocker):
    mocker.patch('builtins.input', return_value='Option 2')
    result = ask_choice('Prompt', ['Option 1', 'Option 2'])
    assert result == 'Option 2'

def test_ask_choice_valid_index(mocker):
    mocker.patch('builtins.input', return_value='1')
    result = ask_choice('Prompt', ['Option 1', 'Option 2'])
    assert result == 'Option 1'

def test_ask_choice_default(mocker):
    mocker.patch('builtins.input', return_value='')
    result = ask_choice('Prompt', ['Option 1', 'Option 2'], default='Option 2')
    assert result == 'Option 2'

def test_ask_text_valid_input(mocker):
    mocker.patch('builtins.input', return_value='Custom Text')
    result = ask_text('Prompt')
    assert result == 'Custom Text'

def test_ask_text_default(mocker):
    mocker.patch('builtins.input', return_value='')
    result = ask_text('Prompt', default='Default Text')
    assert result == 'Default Text'

def test_interactive_job_config(mocker):
    # Mock inputs for a full interactive flow
    mock_inputs = [
        '1',              # Job type (1st option)
        'none',           # Preset
        'folder',         # Input mode
        '/test/in',       # Input folder
        '*.mp4',          # Input filter
        '/test/out',      # Dest folder
        'yes',            # Override output settings
        'mov',            # Container
        'h_265',          # Video codec
        'aac',            # Audio codec
        '5000000'         # Bitrate
    ]
    mocker.patch('builtins.input', side_effect=mock_inputs)
    
    config = interactive_job_config()
    
    assert config['job_type'] == JOB_TYPES[0]
    assert config['preset'] is None
    assert config['input_folder'] == '/test/in'
    assert config['input_filter'] == '*.mp4'
    assert config['input_files'] is None
    assert config['dest_folder'] == '/test/out'
    assert config['output_settings'] == {
        'container': 'mov',
        'video_codec': 'h_265',
        'audio_codec': 'aac',
        'bitrate': 5000000
    }

def test_resolve_input_files_explicit_success(mocker):
    mock_path1 = mocker.MagicMock()
    mock_path1.exists.return_value = True
    mock_path1.is_file.return_value = True
    
    mocker.patch('mediaconvert.inputs.Path', return_value=mock_path1)
    
    result = resolve_input_files(None, '', ['file1.mp4'])
    assert len(result) == 1
    assert result[0] == mock_path1

def test_resolve_input_files_explicit_missing(mocker):
    mock_path1 = mocker.MagicMock()
    mock_path1.exists.return_value = False
    
    mocker.patch('mediaconvert.inputs.Path', return_value=mock_path1)
    
    with pytest.raises(FileNotFoundError, match="not found"):
        resolve_input_files(None, '', ['file1.mp4'])

def test_resolve_input_files_folder_success(mocker):
    mock_folder = mocker.MagicMock()
    mock_folder.exists.return_value = True
    mock_folder.is_dir.return_value = True
    
    mock_file = mocker.MagicMock()
    mock_file.is_file.return_value = True
    
    mock_folder.glob.return_value = [mock_file]
    
    mocker.patch('mediaconvert.inputs.Path', return_value=mock_folder)
    
    result = resolve_input_files('/test/folder', '*.mp4', None)
    assert len(result) == 1
    assert result[0] == mock_file

def test_resolve_input_files_folder_missing(mocker):
    mock_folder = mocker.MagicMock()
    mock_folder.exists.return_value = False
    
    mocker.patch('mediaconvert.inputs.Path', return_value=mock_folder)
    
    with pytest.raises(FileNotFoundError, match="does not exist"):
        resolve_input_files('/test/folder', '*.mp4', None)

def test_get_upload_key():
    seen_names = {}
    path1 = Path('/test/file.mp4')
    
    # First time
    key1 = get_upload_key(path1, seen_names)
    assert key1 == "input/file.mp4"
    assert seen_names['file.mp4'] == 1
    
    # Second time (collision)
    key2 = get_upload_key(path1, seen_names)
    assert key2 == "input/file_1.mp4"
    assert seen_names['file.mp4'] == 2
