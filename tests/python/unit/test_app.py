import pytest
import aws_cdk as cdk
from aws_cdk.assertions import Template
from mediaconvert.app import MediaConvertInfraStack

def test_mediaconvert_infra_stack():
    app = cdk.App()
    stack = MediaConvertInfraStack(app, "TestMediaConvertStack")
    
    template = Template.from_stack(stack)
    
    # Verify that a Role is created for MediaConvert
    template.has_resource_properties("AWS::IAM::Role", {
        "RoleName": "MediaConvertRole-AndroidTranscoder",
        "AssumeRolePolicyDocument": {
            "Statement": [{
                "Action": "sts:AssumeRole",
                "Effect": "Allow",
                "Principal": {
                    "Service": "mediaconvert.amazonaws.com"
                }
            }],
            "Version": "2012-10-17"
        }
    })
    
    # Verify the managed policy attachment
    template.has_resource_properties("AWS::IAM::Role", {
        "ManagedPolicyArns": [
            {"Fn::Join": ["", ["arn:", {"Ref": "AWS::Partition"}, ":iam::aws:policy/AmazonS3FullAccess"]]}
        ]
    })
