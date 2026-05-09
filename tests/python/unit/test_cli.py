import pytest
from unittest.mock import patch
from mediaconvert.cli import parse_args, print_templates, print_presets
from mediaconvert.settings import DEFAULT_JOB_TYPE, JOB_TYPES

def test_parse_args_defaults():
    with patch('sys.argv', ['main.py']):
        args = parse_args()
        assert args.job_type == DEFAULT_JOB_TYPE
        assert args.interactive is False
        assert args.list_templates is False
        assert args.list_presets is False

def test_parse_args_custom():
    test_args = [
        'main.py', 
        '--job-type', 'video-to-audio', 
        '--preset', 'vocals',
        '--interactive'
    ]
    with patch('sys.argv', test_args):
        args = parse_args()
        assert args.job_type == 'video-to-audio'
        assert args.preset == 'vocals'
        assert args.interactive is True

def test_print_templates(capsys, mocker):
    mocker.patch('mediaconvert.cli.list_templates', return_value=['template1', 'template2'])
    print_templates()
    captured = capsys.readouterr()
    assert "Available templates:" in captured.out
    assert "  - template1" in captured.out
    assert "  - template2" in captured.out

def test_print_presets(capsys, mocker):
    mock_presets = {
        JOB_TYPES[0]: ['preset1'],
        JOB_TYPES[1]: ['preset2']
    }
    mocker.patch('mediaconvert.cli.list_presets', return_value=mock_presets)
    
    print_presets()
    captured = capsys.readouterr()
    
    assert "Available presets by job type:" in captured.out
    assert JOB_TYPES[0] in captured.out
    assert "  - preset1" in captured.out
    assert JOB_TYPES[1] in captured.out
    assert "  - preset2" in captured.out
