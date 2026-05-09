import copy
import os
import time
import uuid
from pathlib import Path

from aws_clients import create_aws_clients
from inputs import get_upload_key, resolve_input_files
from settings import DEFAULT_FILTERS, DEFAULT_DEST_FOLDER, ROLE_ARN
from templates import apply_output_settings, load_job_template, set_job_input_and_destination


def run_ad_hoc_pipeline(
    job_type: str = 'video-to-video',
    preset: str | None = None,
    input_folder: str | None = None,
    input_filter: str | None = None,
    input_files: list[str] | None = None,
    dest_folder: str | None = None,
    output_settings: dict | None = None,
):
    s3_resource, s3_client, mc_client = create_aws_clients()
    template_settings = load_job_template(job_type, preset)

    if output_settings:
        apply_output_settings(template_settings, output_settings)

    if input_filter is None:
        input_filter = DEFAULT_FILTERS.get(job_type, '*.mov')

    files_to_process = resolve_input_files(input_folder, input_filter, input_files)
    if not files_to_process:
        raise ValueError('No input files found for processing.')

    dest_folder = dest_folder or DEFAULT_DEST_FOLDER
    os.makedirs(dest_folder, exist_ok=True)

    unique_id = str(uuid.uuid4())[:8]
    bucket_name = f"aryland-temp-convert-{unique_id}"

    print(f"--- Creating Ad-hoc Bucket: {bucket_name} ---")
    s3_client.create_bucket(Bucket=bucket_name)

    try:
        job_ids = []
        seen_names: dict[str, int] = {}
        for file_path in files_to_process:
            print(f"Uploading {file_path}...")
            upload_key = get_upload_key(file_path, seen_names)
            s3_client.upload_file(str(file_path), bucket_name, upload_key)

            job_settings = copy.deepcopy(template_settings)
            set_job_input_and_destination(
                job_settings,
                f"s3://{bucket_name}/{upload_key}",
                f"s3://{bucket_name}/output/",
            )

            response = mc_client.create_job(Role=ROLE_ARN, Settings=job_settings)
            job_ids.append(response['Job']['Id'])

        print('Waiting for transcoding to complete...')
        while job_ids:
            for jid in job_ids[:]:
                status = mc_client.get_job(Id=jid)['Job']['Status']
                if status == 'COMPLETE':
                    job_ids.remove(jid)
                elif status == 'ERROR':
                    print(f"Job {jid} failed.")
                    job_ids.remove(jid)
            if job_ids:
                time.sleep(10)

        print('Downloading results...')
        response = s3_client.list_objects_v2(Bucket=bucket_name, Prefix='output/')
        if 'Contents' in response:
            for obj in response['Contents']:
                key = obj['Key']
                if key.endswith('/'):
                    continue
                local_path = os.path.join(dest_folder, os.path.basename(key))
                s3_client.download_file(bucket_name, key, local_path)

    finally:
        print(f"--- Destroying Ad-hoc Bucket: {bucket_name} ---")
        bucket = s3_resource.Bucket(bucket_name)
        bucket.objects.all().delete()
        bucket.delete()
        print('Cleanup complete.')
