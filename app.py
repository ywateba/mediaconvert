import aws_cdk as cdk
from aws_cdk import (
    Stack,
    aws_iam as iam,
)
from constructs import Construct

class MediaConvertInfraStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # This creates the Role MediaConvert will use
        # We give it a fixed name so it's easy to find
        self.media_role = iam.Role(self, "MediaConvertRole",
            role_name="MediaConvertRole-AndroidTranscoder",
            assumed_by=iam.ServicePrincipal("mediaconvert.amazonaws.com")
        )

        # We give this role "PowerUser" access to S3 for simplicity 
        # so it can read/write to any bucket you create ad-hoc
        self.media_role.add_managed_policy(
            iam.ManagedPolicy.from_aws_managed_policy_name("AmazonS3FullAccess")
        )

app = cdk.App()
MediaConvertInfraStack(app, "MediaConvertStack")
app.synth()
