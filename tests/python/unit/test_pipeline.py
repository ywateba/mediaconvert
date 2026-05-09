import pytest
from unittest.mock import patch, MagicMock, call
from mediaconvert.pipeline import run_ad_hoc_pipeline, inject_watermark, inject_thumbnail_output_group


def _make_clients(mocker):
    mock_s3_resource = MagicMock()
    mock_s3_client = MagicMock()
    mock_mc_client = MagicMock()
    mocker.patch('mediaconvert.pipeline.create_aws_clients', return_value=(mock_s3_resource, mock_s3_client, mock_mc_client))
    return mock_s3_resource, mock_s3_client, mock_mc_client


def _mock_file(name='file.mp4'):
    mock_file = MagicMock()
    mock_file.__str__.return_value = f'/test/{name}'
    mock_file.name = name
    mock_file.stem = name.rsplit('.', 1)[0]
    mock_file.suffix = '.' + name.rsplit('.', 1)[1]
    return mock_file


# --- Unit tests for helper functions ---

def test_inject_watermark():
    settings = {
        "OutputGroups": [
            {"Outputs": [{"VideoDescription": {}}]}
        ]
    }
    inject_watermark(settings, "s3://bucket/wm/logo.png")
    vp = settings["OutputGroups"][0]["Outputs"][0]["VideoDescription"]["VideoPreprocessors"]
    assert "ImageInserter" in vp
    assert vp["ImageInserter"]["InsertableImages"][0]["ImageUri"] == "s3://bucket/wm/logo.png"


def test_inject_watermark_skips_audio_outputs():
    settings = {
        "OutputGroups": [
            {"Outputs": [{"AudioDescriptions": []}]}  # no VideoDescription
        ]
    }
    inject_watermark(settings, "s3://bucket/wm/logo.png")
    # No VideoPreprocessors should be added to audio-only output
    assert "VideoPreprocessors" not in settings["OutputGroups"][0]["Outputs"][0]


def test_inject_thumbnail_output_group():
    settings = {"OutputGroups": []}
    inject_thumbnail_output_group(settings, "s3://bucket/output/")
    assert len(settings["OutputGroups"]) == 1
    group = settings["OutputGroups"][0]
    assert group["Name"] == "Thumbnail"
    assert group["Outputs"][0]["VideoDescription"]["CodecSettings"]["Codec"] == "FRAME_CAPTURE"


# --- Integration-style pipeline tests ---

def test_run_ad_hoc_pipeline_no_files(mocker):
    _make_clients(mocker)
    mocker.patch('mediaconvert.pipeline.load_job_template', return_value={})
    mocker.patch('mediaconvert.pipeline.resolve_input_files', return_value=[])

    with pytest.raises(ValueError, match="No input files found"):
        run_ad_hoc_pipeline()


@patch('mediaconvert.pipeline.time.sleep', return_value=None)
@patch('mediaconvert.pipeline.os.makedirs', return_value=None)
def test_run_ad_hoc_pipeline_success(mock_makedirs, mock_sleep, mocker):
    mock_s3_resource, mock_s3_client, mock_mc_client = _make_clients(mocker)
    mocker.patch('mediaconvert.pipeline.load_job_template', return_value={"OutputGroups": []})
    mocker.patch('mediaconvert.pipeline.resolve_input_files', return_value=[_mock_file()])
    mocker.patch('mediaconvert.pipeline.get_upload_key', return_value='input/file.mp4')
    mocker.patch('mediaconvert.pipeline.set_job_input_and_destination', return_value=None)
    mocker.patch('mediaconvert.pipeline.uuid.uuid4', return_value='12345678-uuid')

    mock_mc_client.create_job.return_value = {'Job': {'Id': 'job-123'}}
    mock_mc_client.get_job.side_effect = [
        {'Job': {'Status': 'SUBMITTED'}},
        {'Job': {'Status': 'COMPLETE'}}
    ]
    mock_s3_client.list_objects_v2.return_value = {
        'Contents': [{'Key': 'output/'}, {'Key': 'output/file.mp4'}]
    }

    run_ad_hoc_pipeline(dest_folder='/test/dest')

    mock_s3_client.create_bucket.assert_called_once_with(Bucket='aryland-temp-convert-12345678')
    mock_s3_client.upload_file.assert_called_once_with('/test/file.mp4', 'aryland-temp-convert-12345678', 'input/file.mp4')
    mock_mc_client.create_job.assert_called_once()
    assert mock_mc_client.get_job.call_count == 2
    mock_s3_client.download_file.assert_called_once_with('aryland-temp-convert-12345678', 'output/file.mp4', '/test/dest/file.mp4')
    mock_s3_resource.Bucket.return_value.objects.all.return_value.delete.assert_called_once()
    mock_s3_resource.Bucket.return_value.delete.assert_called_once()


@patch('mediaconvert.pipeline.time.sleep', return_value=None)
@patch('mediaconvert.pipeline.os.makedirs', return_value=None)
def test_run_ad_hoc_pipeline_with_watermark(mock_makedirs, mock_sleep, mocker):
    mock_s3_resource, mock_s3_client, mock_mc_client = _make_clients(mocker)
    mocker.patch('mediaconvert.pipeline.load_job_template', return_value={"OutputGroups": [{"Outputs": [{"VideoDescription": {}}]}]})
    mocker.patch('mediaconvert.pipeline.resolve_input_files', return_value=[_mock_file()])
    mocker.patch('mediaconvert.pipeline.get_upload_key', return_value='input/file.mp4')
    mocker.patch('mediaconvert.pipeline.set_job_input_and_destination', return_value=None)
    mocker.patch('mediaconvert.pipeline.uuid.uuid4', return_value='12345678-uuid')
    mock_mc_client.create_job.return_value = {'Job': {'Id': 'job-123'}}
    mock_mc_client.get_job.return_value = {'Job': {'Status': 'COMPLETE'}}
    mock_s3_client.list_objects_v2.return_value = {}

    run_ad_hoc_pipeline(dest_folder='/test/dest', watermark='/tmp/logo.png')

    # Watermark should be uploaded to S3
    upload_calls = [str(c) for c in mock_s3_client.upload_file.call_args_list]
    assert any('logo.png' in c for c in upload_calls)


@patch('mediaconvert.pipeline.time.sleep', return_value=None)
@patch('mediaconvert.pipeline.os.makedirs', return_value=None)
def test_run_ad_hoc_pipeline_job_error(mock_makedirs, mock_sleep, mocker):
    mock_s3_resource, mock_s3_client, mock_mc_client = _make_clients(mocker)
    mocker.patch('mediaconvert.pipeline.load_job_template', return_value={})
    mocker.patch('mediaconvert.pipeline.resolve_input_files', return_value=[_mock_file()])
    mocker.patch('mediaconvert.pipeline.get_upload_key', return_value='input/file.mp4')
    mocker.patch('mediaconvert.pipeline.set_job_input_and_destination', return_value=None)
    mock_mc_client.create_job.return_value = {'Job': {'Id': 'job-error'}}
    mock_mc_client.get_job.return_value = {'Job': {'Status': 'ERROR'}}
    mock_s3_client.list_objects_v2.return_value = {}

    run_ad_hoc_pipeline()

    mock_mc_client.get_job.assert_called_once()
    mock_s3_resource.Bucket.return_value.objects.all.return_value.delete.assert_called_once()
    mock_s3_resource.Bucket.return_value.delete.assert_called_once()
