from mediaconvert.settings import PROFILE_NAME, REGION
import boto3


def create_aws_clients():
    session = boto3.Session(profile_name=PROFILE_NAME, region_name=REGION)
    s3_resource = session.resource('s3')
    s3_client = session.client('s3')
    
    # Fetch account-specific endpoint for MediaConvert
    mc_client = session.client('mediaconvert')
    try:
        endpoints = mc_client.describe_endpoints()
        if 'Endpoints' in endpoints and len(endpoints['Endpoints']) > 0:
            endpoint_url = endpoints['Endpoints'][0]['Url']
            mc_client = session.client('mediaconvert', endpoint_url=endpoint_url)
    except Exception as e:
        print(f"Warning: Failed to fetch MediaConvert endpoint: {e}")
        
    return s3_resource, s3_client, mc_client
