import pytest
from unittest.mock import patch, MagicMock
from main import main

def test_main_list_templates(mocker):
    mock_args = MagicMock()
    mock_args.list_templates = True
    mocker.patch('main.parse_args', return_value=mock_args)
    mock_print = mocker.patch('main.print_templates')
    
    with pytest.raises(SystemExit) as e:
        main()
        
    assert e.value.code == 0
    mock_print.assert_called_once()

def test_main_list_presets(mocker):
    mock_args = MagicMock()
    mock_args.list_templates = False
    mock_args.list_presets = True
    mocker.patch('main.parse_args', return_value=mock_args)
    mock_print = mocker.patch('main.print_presets')
    
    with pytest.raises(SystemExit) as e:
        main()
        
    assert e.value.code == 0
    mock_print.assert_called_once()

def test_main_interactive(mocker):
    mock_args = MagicMock()
    mock_args.list_templates = False
    mock_args.list_presets = False
    mock_args.interactive = True
    mocker.patch('main.parse_args', return_value=mock_args)
    
    mock_interactive = mocker.patch('main.interactive_job_config', return_value={'job_type': 'test'})
    mock_run = mocker.patch('main.run_ad_hoc_pipeline')
    
    main()
    
    mock_interactive.assert_called_once()
    mock_run.assert_called_once_with(job_type='test')

def test_main_cli_args(mocker):
    mock_args = MagicMock()
    mock_args.list_templates = False
    mock_args.list_presets = False
    mock_args.interactive = False
    mock_args.job_type = 'video-to-video'
    mock_args.preset = None
    mock_args.input_folder = '/in'
    mock_args.input_filter = '*.mp4'
    mock_args.input_files = None
    mock_args.dest_folder = '/out'
    mock_args.output_container = 'mp4'
    mock_args.output_video_codec = None
    mock_args.output_audio_codec = None
    mock_args.output_bitrate = None
    
    mocker.patch('main.parse_args', return_value=mock_args)
    mock_run = mocker.patch('main.run_ad_hoc_pipeline')
    
    main()
    
    mock_run.assert_called_once_with(
        job_type='video-to-video',
        preset=None,
        input_folder='/in',
        input_filter='*.mp4',
        input_files=None,
        dest_folder='/out',
        output_settings={'container': 'mp4'}
    )
