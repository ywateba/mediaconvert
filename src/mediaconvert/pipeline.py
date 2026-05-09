import copy
import os
import time
import uuid
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn

from mediaconvert.aws_clients import create_aws_clients
from mediaconvert.inputs import get_upload_key, resolve_input_files
from mediaconvert.settings import DEFAULT_FILTERS, DEFAULT_DEST_FOLDER, ROLE_ARN
from mediaconvert.templates import apply_output_settings, load_job_template, set_job_input_and_destination
from mediaconvert.transcribe import AUDIO_OUTPUT_JOB_TYPES, run_aws_transcription

console = Console()

_VIDEO_JOB_TYPES = {"video-to-video", "video-to-audio"}


def inject_watermark(job_settings: dict, s3_watermark_uri: str, opacity: float = 0.7) -> None:
    """Inject an Image Inserter graphic overlay into all video outputs."""
    overlay = {
        "ImageInserter": {
            "InsertableImages": [
                {
                    "ImageX": 10,
                    "ImageY": 10,
                    "Opacity": int(opacity * 100),
                    "ImageUri": s3_watermark_uri,
                    "Layer": 1,
                    "Width": 0,
                    "Height": 0,
                }
            ]
        }
    }
    for output_group in job_settings.get("OutputGroups", []):
        for output in output_group.get("Outputs", []):
            vc = output.get("VideoDescription")
            if vc is not None:
                vc.setdefault("VideoPreprocessors", {}).update(overlay)


def inject_thumbnail_output_group(job_settings: dict, s3_output_prefix: str) -> None:
    """Append a File Group output group configured for thumbnail frame capture."""
    thumbnail_group = {
        "Name": "Thumbnail",
        "OutputGroupSettings": {
            "Type": "FILE_GROUP_SETTINGS",
            "FileGroupSettings": {"Destination": f"{s3_output_prefix}thumbnails/"},
        },
        "Outputs": [
            {
                "NameModifier": "_thumbnail",
                "ContainerSettings": {"Container": "RAW"},
                "VideoDescription": {
                    "Width": 1280,
                    "Height": 720,
                    "CodecSettings": {
                        "Codec": "FRAME_CAPTURE",
                        "FrameCaptureSettings": {
                            "FramerateNumerator": 1,
                            "FramerateDenominator": 5,
                            "MaxCaptures": 1,
                            "Quality": 80,
                        },
                    },
                },
            }
        ],
    }
    job_settings.setdefault("OutputGroups", []).append(thumbnail_group)


def run_ad_hoc_pipeline(
    job_type: str = "video-to-video",
    preset: str | None = None,
    input_folder: str | None = None,
    input_filter: str | None = None,
    input_files: list[str] | None = None,
    dest_folder: str | None = None,
    output_settings: dict | None = None,
    watermark: str | None = None,
    generate_thumbnail: bool = False,
    transcribe: bool = False,
    language: str = "en-US",
) -> None:
    s3_resource, s3_client, mc_client = create_aws_clients()
    template_settings = load_job_template(job_type, preset)

    if output_settings:
        apply_output_settings(template_settings, output_settings)

    if input_filter is None:
        input_filter = DEFAULT_FILTERS.get(job_type, "*.mov")

    files_to_process = resolve_input_files(input_folder, input_filter, input_files)
    if not files_to_process:
        raise ValueError("No input files found for processing.")

    dest_folder = dest_folder or DEFAULT_DEST_FOLDER
    os.makedirs(dest_folder, exist_ok=True)

    unique_id = str(uuid.uuid4())[:8]
    bucket_name = f"aryland-temp-convert-{unique_id}"

    console.print(Panel(
        f"[bold cyan]AWS MediaConvert[/bold cyan]\n"
        f"Job: [green]{job_type}[/green] | Preset: [green]{preset or 'default'}[/green] | "
        f"Files: [yellow]{len(files_to_process)}[/yellow] | Bucket: [dim]{bucket_name}[/dim] | "
        f"Transcribe: {'[green]Yes[/green]' if transcribe else '[dim]No[/dim]'}",
        expand=False,
    ))

    with console.status(f"[cyan]Creating bucket [bold]{bucket_name}[/bold]...[/cyan]"):
        s3_client.create_bucket(Bucket=bucket_name)

    try:
        job_ids = []
        seen_names: dict[str, int] = {}

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TimeElapsedColumn(),
            console=console,
        ) as progress:
            upload_task = progress.add_task("[cyan]Uploading files...[/cyan]", total=len(files_to_process))

            for file_path in files_to_process:
                upload_key = get_upload_key(file_path, seen_names)
                s3_client.upload_file(str(file_path), bucket_name, upload_key)
                progress.advance(upload_task)
                progress.update(upload_task, description=f"[cyan]Uploaded: {file_path.name}[/cyan]")

                job_settings = copy.deepcopy(template_settings)
                s3_output_prefix = f"s3://{bucket_name}/output/"
                set_job_input_and_destination(
                    job_settings,
                    f"s3://{bucket_name}/{upload_key}",
                    s3_output_prefix,
                )

                if watermark and job_type in _VIDEO_JOB_TYPES:
                    # Upload watermark to S3 and inject
                    wm_key = f"watermark/{Path(watermark).name}"
                    with console.status("[cyan]Uploading watermark...[/cyan]"):
                        s3_client.upload_file(watermark, bucket_name, wm_key)
                    inject_watermark(job_settings, f"s3://{bucket_name}/{wm_key}")

                if generate_thumbnail and job_type in _VIDEO_JOB_TYPES:
                    inject_thumbnail_output_group(job_settings, s3_output_prefix)

                response = mc_client.create_job(Role=ROLE_ARN, Settings=job_settings)
                job_ids.append(response["Job"]["Id"])

        # Poll until all jobs complete
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            wait_task = progress.add_task(
                f"[cyan]Waiting for {len(job_ids)} MediaConvert job(s)...[/cyan]", total=None
            )
            while job_ids:
                for jid in job_ids[:]:
                    status = mc_client.get_job(Id=jid)["Job"]["Status"]
                    if status == "COMPLETE":
                        job_ids.remove(jid)
                        console.print(f"  [green]✓ Job {jid} complete[/green]")
                    elif status == "ERROR":
                        job_ids.remove(jid)
                        console.print(f"  [red]✗ Job {jid} failed[/red]")
                if job_ids:
                    time.sleep(10)
            progress.update(wait_task, description="[green]All jobs finished[/green]", completed=1, total=1)

        # Download outputs
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TimeElapsedColumn(),
            console=console,
        ) as progress:
            response = s3_client.list_objects_v2(Bucket=bucket_name, Prefix="output/")
            objects = [o for o in response.get("Contents", []) if not o["Key"].endswith("/")]
            dl_task = progress.add_task("[cyan]Downloading outputs...[/cyan]", total=len(objects))
            for obj in objects:
                key = obj["Key"]
                local_path = os.path.join(dest_folder, os.path.basename(key))
                s3_client.download_file(bucket_name, key, local_path)
                progress.advance(dl_task)

    finally:
        with console.status(f"[dim]Cleaning up bucket {bucket_name}...[/dim]"):
            bucket = s3_resource.Bucket(bucket_name)
            bucket.objects.all().delete()
            bucket.delete()
        console.print("[bold green]✓ All done! Bucket cleaned up.[/bold green]")

    # --- Transcription (after cleanup so it doesn't block teardown) ---
    if transcribe and job_type in AUDIO_OUTPUT_JOB_TYPES:
        _, transcribe_client, _ = create_aws_clients()
        # Build S3 URIs for all audio outputs in the temp bucket (already downloaded)
        # We transcribe the local files using the filenames we know
        audio_files_in_dest = [
            f for f in Path(dest_folder).glob("*.mp3")
        ] + [
            f for f in Path(dest_folder).glob("*.wav")
        ]
        if audio_files_in_dest:
            # Re-upload audio to a dedicated transcribe bucket, or use local files
            # Simpler: use boto3 transcribe with local file URI via a temp S3 upload
            console.print("[cyan]Starting AWS Transcription jobs...[/cyan]")
            unique_id_short = str(uuid.uuid4())[:8]
            # Upload audio files for transcription
            tr_bucket = f"aryland-temp-transcribe-{unique_id_short}"
            s3_client.create_bucket(Bucket=tr_bucket)
            try:
                audio_s3_uris = []
                for af in audio_files_in_dest:
                    key = f"audio/{af.name}"
                    s3_client.upload_file(str(af), tr_bucket, key)
                    audio_s3_uris.append(f"s3://{tr_bucket}/{key}")
                
                # AWS Transcribe language codes use dashes e.g. en-US not en
                lang_code = language if "-" in language else f"{language}-US" if language == "en" else language
                run_aws_transcription(
                    audio_s3_uris=audio_s3_uris,
                    dest_folder=dest_folder,
                    transcribe_client=transcribe_client,
                    language_code=lang_code,
                    unique_id=unique_id,
                )
            finally:
                tr_bkt = s3_resource.Bucket(tr_bucket)
                tr_bkt.objects.all().delete()
                tr_bkt.delete()
