import pytest
from unittest.mock import patch, MagicMock
from mediaconvert.main import main


def _base_args(**kwargs):
    args = MagicMock()
    args.list_templates = False
    args.list_presets = False
    args.interactive = False
    args.local = False
    args.gpu = False
    args.watermark = None
    args.thumbnail = False
    args.transcribe = False
    args.language = 'en'
    args.whisper_model = 'base'
    args.job_type = 'video-to-video'
    args.preset = None
    args.input_folder = None
    args.input_filter = None
    args.input_files = None
    args.dest_folder = '/out'
    args.output_container = None
    args.output_video_codec = None
    args.output_audio_codec = None
    args.output_bitrate = None
    for k, v in kwargs.items():
        setattr(args, k, v)
    return args


def test_main_list_templates(mocker):
    mocker.patch('mediaconvert.main.parse_args', return_value=_base_args(list_templates=True))
    mock_print = mocker.patch('mediaconvert.main.print_templates')
    with pytest.raises(SystemExit) as e:
        main()
    assert e.value.code == 0
    mock_print.assert_called_once()


def test_main_list_presets(mocker):
    mocker.patch('mediaconvert.main.parse_args', return_value=_base_args(list_presets=True))
    mock_print = mocker.patch('mediaconvert.main.print_presets')
    with pytest.raises(SystemExit) as e:
        main()
    assert e.value.code == 0
    mock_print.assert_called_once()


def test_main_interactive(mocker):
    mocker.patch('mediaconvert.main.parse_args', return_value=_base_args(interactive=True))
    mock_interactive = mocker.patch('mediaconvert.main.interactive_job_config', return_value={'job_type': 'test'})
    mock_run = mocker.patch('mediaconvert.main.run_ad_hoc_pipeline')
    mocker.patch('mediaconvert.main.run_local_pipeline')
    main()
    mock_interactive.assert_called_once()
    # Interactive config is merged into the base config dict; enhancement flags come from CLI args
    _, kwargs = mock_run.call_args
    assert kwargs['job_type'] == 'test'
    assert kwargs['watermark'] is None
    assert kwargs['transcribe'] is False


def test_main_aws_pipeline(mocker):
    mocker.patch('mediaconvert.main.parse_args', return_value=_base_args(output_container='mp4'))
    mock_run = mocker.patch('mediaconvert.main.run_ad_hoc_pipeline')
    mocker.patch('mediaconvert.main.run_local_pipeline')
    main()
    mock_run.assert_called_once_with(
        job_type='video-to-video',
        preset=None,
        input_folder=None,
        input_filter=None,
        input_files=None,
        dest_folder='/out',
        output_settings={'container': 'mp4'},
        watermark=None,
        generate_thumbnail=False,
        transcribe=False,
        language='en',
    )


def test_main_local_pipeline(mocker):
    mocker.patch('mediaconvert.main.parse_args', return_value=_base_args(local=True))
    mocker.patch('mediaconvert.main.run_ad_hoc_pipeline')
    mock_run = mocker.patch('mediaconvert.main.run_local_pipeline')
    main()
    mock_run.assert_called_once()
    _, kwargs = mock_run.call_args
    assert kwargs['use_gpu'] is False
    assert kwargs['watermark'] is None
    assert kwargs['generate_thumbnail'] is False


def test_main_local_with_gpu(mocker):
    mocker.patch('mediaconvert.main.parse_args', return_value=_base_args(local=True, gpu=True))
    mocker.patch('mediaconvert.main.run_ad_hoc_pipeline')
    mock_run = mocker.patch('mediaconvert.main.run_local_pipeline')
    main()
    _, kwargs = mock_run.call_args
    assert kwargs['use_gpu'] is True


def test_main_with_watermark_and_thumbnail(mocker):
    mocker.patch('mediaconvert.main.parse_args', return_value=_base_args(
        watermark='/assets/logo.png', thumbnail=True
    ))
    mock_run = mocker.patch('mediaconvert.main.run_ad_hoc_pipeline')
    mocker.patch('mediaconvert.main.run_local_pipeline')
    main()
    _, kwargs = mock_run.call_args
    assert kwargs['watermark'] == '/assets/logo.png'
    assert kwargs['generate_thumbnail'] is True
