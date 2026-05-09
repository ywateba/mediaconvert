from settings import PROFILE_NAME, REGION


def create_aws_clients():
    import boto3

    session = boto3.Session(profile_name=PROFILE_NAME)
    s3_resource = session.resource('s3')
    s3_client = session.client('s3')
    mc_client = session.client('mediaconvert', region_name=REGION)

    endpoints = mc_client.describe_endpoints()
    mc_url = endpoints['Endpoints'][0]['Url']
    mc_client = session.client('mediaconvert', region_name=REGION, endpoint_url=mc_url)

    return s3_resource, s3_client, mc_client
