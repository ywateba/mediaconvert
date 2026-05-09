import pytest
from mediaconvert.aws_clients import create_aws_clients

def test_create_aws_clients_success(mocker):
    # Mock boto3.Session
    mock_session_cls = mocker.patch('mediaconvert.aws_clients.boto3.Session')
    mock_session_instance = mock_session_cls.return_value
    
    # Mock resources and clients
    mock_s3_resource = mocker.MagicMock()
    mock_s3_client = mocker.MagicMock()
    mock_mc_client_initial = mocker.MagicMock()
    mock_mc_client_final = mocker.MagicMock()
    
    # Configure the session to return our mocks
    mock_session_instance.resource.side_effect = lambda service_name: mock_s3_resource if service_name == 's3' else mocker.DEFAULT
    
    def mock_client_side_effect(service_name, endpoint_url=None):
        if service_name == 's3':
            return mock_s3_client
        if service_name == 'mediaconvert':
            if endpoint_url:
                return mock_mc_client_final
            return mock_mc_client_initial
        return mocker.DEFAULT

    mock_session_instance.client.side_effect = mock_client_side_effect
    
    # Setup describe_endpoints response
    mock_mc_client_initial.describe_endpoints.return_value = {
        'Endpoints': [{'Url': 'https://custom.mediaconvert.endpoint.com'}]
    }

    # Execute
    s3_resource, s3_client, mc_client = create_aws_clients()

    # Assert
    assert s3_resource == mock_s3_resource
    assert s3_client == mock_s3_client
    assert mc_client == mock_mc_client_final
    
    mock_mc_client_initial.describe_endpoints.assert_called_once()
    mock_session_instance.client.assert_any_call('mediaconvert', endpoint_url='https://custom.mediaconvert.endpoint.com')


def test_create_aws_clients_fallback_on_error(mocker):
    # Test fallback to initial client if describe_endpoints fails
    mock_session_cls = mocker.patch('mediaconvert.aws_clients.boto3.Session')
    mock_session_instance = mock_session_cls.return_value
    
    mock_s3_resource = mocker.MagicMock()
    mock_s3_client = mocker.MagicMock()
    mock_mc_client_initial = mocker.MagicMock()
    
    mock_session_instance.resource.return_value = mock_s3_resource
    
    def mock_client_side_effect(service_name, endpoint_url=None):
        if service_name == 's3':
            return mock_s3_client
        if service_name == 'mediaconvert':
            return mock_mc_client_initial
        return mocker.DEFAULT

    mock_session_instance.client.side_effect = mock_client_side_effect
    
    # Make describe_endpoints throw an exception
    mock_mc_client_initial.describe_endpoints.side_effect = Exception("API Error")

    # Execute
    s3_resource, s3_client, mc_client = create_aws_clients()

    # Assert
    assert s3_resource == mock_s3_resource
    assert s3_client == mock_s3_client
    assert mc_client == mock_mc_client_initial  # Returns the initial client without endpoint_url
