import pytest
from unittest.mock import patch, MagicMock
from pipeline import run_ad_hoc_pipeline

def test_run_ad_hoc_pipeline_no_files(mocker):
    mocker.patch('pipeline.create_aws_clients', return_value=(MagicMock(), MagicMock(), MagicMock()))
    mocker.patch('pipeline.load_job_template', return_value={})
    mocker.patch('pipeline.resolve_input_files', return_value=[])
    
    with pytest.raises(ValueError, match="No input files found"):
        run_ad_hoc_pipeline()

@patch('pipeline.time.sleep', return_value=None)
@patch('pipeline.os.makedirs', return_value=None)
def test_run_ad_hoc_pipeline_success(mock_makedirs, mock_sleep, mocker):
    mock_s3_resource = MagicMock()
    mock_s3_client = MagicMock()
    mock_mc_client = MagicMock()
    
    mocker.patch('pipeline.create_aws_clients', return_value=(mock_s3_resource, mock_s3_client, mock_mc_client))
    mocker.patch('pipeline.load_job_template', return_value={})
    
    mock_file = MagicMock()
    mock_file.__str__.return_value = '/test/file.mp4'
    mock_file.name = 'file.mp4'
    mock_file.stem = 'file'
    mock_file.suffix = '.mp4'
    mocker.patch('pipeline.resolve_input_files', return_value=[mock_file])
    mocker.patch('pipeline.get_upload_key', return_value='input/file.mp4')
    mocker.patch('pipeline.set_job_input_and_destination', return_value=None)
    
    mock_mc_client.create_job.return_value = {'Job': {'Id': 'job-123'}}
    
    # First call to get_job returns SUBMITTED, second returns COMPLETE
    mock_mc_client.get_job.side_effect = [
        {'Job': {'Status': 'SUBMITTED'}},
        {'Job': {'Status': 'COMPLETE'}}
    ]
    
    mock_s3_client.list_objects_v2.return_value = {
        'Contents': [
            {'Key': 'output/'}, # directory
            {'Key': 'output/file.mp4'}
        ]
    }
    
    mocker.patch('pipeline.uuid.uuid4', return_value='12345678-uuid')
    
    run_ad_hoc_pipeline(dest_folder='/test/dest')
    
    # Verify bucket creation
    mock_s3_client.create_bucket.assert_called_once_with(Bucket='aryland-temp-convert-12345678')
    
    # Verify file upload
    mock_s3_client.upload_file.assert_called_once_with('/test/file.mp4', 'aryland-temp-convert-12345678', 'input/file.mp4')
    
    # Verify job creation
    mock_mc_client.create_job.assert_called_once()
    
    # Verify polling
    assert mock_mc_client.get_job.call_count == 2
    
    # Verify download
    mock_s3_client.download_file.assert_called_once_with('aryland-temp-convert-12345678', 'output/file.mp4', '/test/dest/file.mp4')
    
    # Verify cleanup
    mock_s3_resource.Bucket.assert_called_once_with('aryland-temp-convert-12345678')
    mock_s3_resource.Bucket.return_value.objects.all.return_value.delete.assert_called_once()
    mock_s3_resource.Bucket.return_value.delete.assert_called_once()


@patch('pipeline.time.sleep', return_value=None)
@patch('pipeline.os.makedirs', return_value=None)
def test_run_ad_hoc_pipeline_job_error(mock_makedirs, mock_sleep, mocker):
    mock_s3_resource = MagicMock()
    mock_s3_client = MagicMock()
    mock_mc_client = MagicMock()
    
    mocker.patch('pipeline.create_aws_clients', return_value=(mock_s3_resource, mock_s3_client, mock_mc_client))
    mocker.patch('pipeline.load_job_template', return_value={})
    
    mock_file = MagicMock()
    mocker.patch('pipeline.resolve_input_files', return_value=[mock_file])
    mocker.patch('pipeline.get_upload_key', return_value='input/file.mp4')
    mocker.patch('pipeline.set_job_input_and_destination', return_value=None)
    
    mock_mc_client.create_job.return_value = {'Job': {'Id': 'job-error'}}
    
    # Job fails immediately
    mock_mc_client.get_job.return_value = {'Job': {'Status': 'ERROR'}}
    
    mock_s3_client.list_objects_v2.return_value = {}
    
    run_ad_hoc_pipeline()
    
    # Polling should exit due to ERROR
    mock_mc_client.get_job.assert_called_once()
    
    # Verify cleanup STILL ran despite error
    mock_s3_resource.Bucket.return_value.objects.all.return_value.delete.assert_called_once()
    mock_s3_resource.Bucket.return_value.delete.assert_called_once()
