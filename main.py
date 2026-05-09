import boto3
import os
import time
import uuid

# Configuration
PROFILE_NAME = 'personal'
SOURCE_FOLDER = '/home/arywatt/Downloads/test02'
DEST_FOLDER = '/home/arywatt/Downloads/output_02'
REGION = 'us-east-1'
# You still need the Role ARN from your CDK deployment
ROLE_ARN = 'arn:aws:iam::470769016866:role/MediaConvertRole-CLI'

session = boto3.Session(profile_name=PROFILE_NAME)
s3_resource = session.resource('s3')
s3_client = session.client('s3')
mc_client = session.client('mediaconvert', region_name=REGION)

# Get MediaConvert endpoint
endpoints = mc_client.describe_endpoints()
mc_url = endpoints['Endpoints'][0]['Url']
mc_client = session.client('mediaconvert', region_name=REGION, endpoint_url=mc_url)

def run_ad_hoc_pipeline():
    # 1. Create Ad-hoc Bucket with a unique ID
    unique_id = str(uuid.uuid4())[:8]
    bucket_name = f"aryland-temp-convert-{unique_id}"
    
    print(f"--- Creating Ad-hoc Bucket: {bucket_name} ---")
    s3_client.create_bucket(Bucket=bucket_name)

    try:
        # 2. Upload and Start Jobs
        job_ids = []
        for filename in os.listdir(SOURCE_FOLDER):
            if filename.lower().endswith(".mov"):
                print(f"Uploading {filename}...")
                s3_client.upload_file(os.path.join(SOURCE_FOLDER, filename), bucket_name, f"input/{filename}")
                
                # Trigger job (Input: /input/, Output: /output/)
                response = mc_client.create_job(
                    Role=ROLE_ARN,
                    Settings={
                        "Inputs": [{
                            "FileInput": f"s3://{bucket_name}/input/{filename}",
                            # 1. Rotate AUTO fixes smartphone orientation metadata
                            "VideoSelector": {
                                "Rotate": "AUTO" 
                            },
                            "AudioSelectors": {
                                "Audio Selector 1": {
                                    "DefaultSelection": "DEFAULT"
                                }
                            }
                        }],
                        "OutputGroups": [{
                            "Name": "File Group",
                            "OutputGroupSettings": {
                                "Type": "FILE_GROUP_SETTINGS",
                                "FileGroupSettings": {"Destination": f"s3://{bucket_name}/output/"}
                            },
                            "Outputs": [{
                                "VideoDescription": {
                                    "CodecSettings": {
                                        "Codec": "H_264",
                                        "H264Settings": {
                                            # 2. High Quality QVBR settings (No Width/Height means keep original)
                                            "RateControlMode": "QVBR",
                                            "QvbrSettings": {
                                                "QvbrQualityLevel": 8 # Scale of 1-10. 8 is high quality.
                                            },
                                            "MaxBitrate": 15000000, # 15 Mbps max ceiling
                                            "SceneChangeDetect": "ENABLED"
                                        }
                                    }
                                },
                                "AudioDescriptions": [{
                                    "AudioSourceName": "Audio Selector 1",
                                    "CodecSettings": {
                                        "Codec": "AAC",
                                        "AacSettings": {
                                            "Bitrate": 192000, # Increased to 192k for better audio
                                            "CodingMode": "CODING_MODE_2_0",
                                            "SampleRate": 48000
                                        }
                                    },
                                    # 3. Audio Normalization to make sure volume is "good enough"
                                    "AudioNormalizationSettings": {
                                        "Algorithm": "ITU_BS_1770_4",
                                        "AlgorithmControl": "CORRECT_AUDIO",
                                        "TargetLkfs": -20.0 # -20 is a great target for mobile/web viewing
                                    }
                                }],
                                "ContainerSettings": {
                                    "Container": "MP4",
                                    "Mp4Settings": {
                                        "MoovPlacement": "NORMAL"
                                    }
                                }
                            }]
                        }]
                    }
                )
                job_ids.append(response['Job']['Id'])

        # 3. Wait for all jobs to complete
        print("Waiting for transcoding to complete...")
        while job_ids:
            for jid in job_ids[:]:
                status = mc_client.get_job(Id=jid)['Job']['Status']
                if status == 'COMPLETE':
                    job_ids.remove(jid)
                elif status == 'ERROR':
                    print(f"Job {jid} failed.")
                    job_ids.remove(jid)
            if job_ids: time.sleep(10)

        # 4. Download Outputs
        print("Downloading results...")
        response = s3_client.list_objects_v2(Bucket=bucket_name, Prefix='output/')
        if 'Contents' in response:
            for obj in response['Contents']:
                if obj['Key'].endswith('.mp4'):
                    local_path = os.path.join(DEST_FOLDER, os.path.basename(obj['Key']))
                    s3_client.download_file(bucket_name, obj['Key'], local_path)

    finally:
        # 5. Cleanup: Delete all objects then the bucket
        print(f"--- Destroying Ad-hoc Bucket: {bucket_name} ---")
        bucket = s3_resource.Bucket(bucket_name)
        bucket.objects.all().delete()
        bucket.delete()
        print("Cleanup complete.")

if __name__ == "__main__":
    if not os.path.exists(DEST_FOLDER): os.makedirs(DEST_FOLDER)
    run_ad_hoc_pipeline()
