"""
transcribe.py – Transcription module for MediaConvert.

Supports two backends:
  - Local: OpenAI Whisper (runs inside Docker)
  - AWS:   Amazon Transcribe (async managed service)
"""

import json
import os
import time
import subprocess
from pathlib import Path

from rich.console import Console
from rich.status import Status

console = Console()

# Audio job types that produce output we can transcribe
AUDIO_OUTPUT_JOB_TYPES = {"video-to-audio", "audio-to-audio"}


# ---------------------------------------------------------------------------
# Local Whisper (runs inside the mediaconvert-local Docker image)
# ---------------------------------------------------------------------------

def get_whisper_command(audio_filename: str, language: str = "en", model: str = "base") -> list[str]:
    """
    Build the whisper CLI command to run inside the Docker container.
    Outputs .txt, .srt, .vtt alongside the audio in /output.
    """
    in_name = f"/output/{audio_filename}"
    return [
        "whisper", in_name,
        "--language", language,
        "--model", model,
        "--output_dir", "/output",
        "--output_format", "all",
        "--device", "cpu",   # overridden to 'cuda' when use_gpu=True
    ]


def get_whisper_command_gpu(audio_filename: str, language: str = "en", model: str = "base") -> list[str]:
    cmd = get_whisper_command(audio_filename, language, model)
    # Replace --device cpu with --device cuda
    idx = cmd.index("cpu")
    cmd[idx] = "cuda"
    return cmd


def get_mms_command(audio_filename: str, language: str = "eng", model: str = "facebook/mms-1b-all") -> list[str]:
    in_name = f"/output/{audio_filename}"
    return [
        "python", "/src/mediaconvert/mms_transcribe.py",
        in_name,
        "--language", language,
        "--model", model,
        "--output_dir", "/output"
    ]


def run_local_transcription(
    audio_filenames: list[str],
    abs_output_dir: str,
    use_gpu: bool = False,
    language: str = "en",
    model: str = "base",
    mms_model: str = "facebook/mms-1b-all",
    docker_image: str = "mediaconvert-local",
    transcriber: str = "whisper",
    progress = None,
) -> None:
    """
    Run Whisper or MMS inside Docker for each audio file in audio_filenames.
    Mounts abs_output_dir as /output (read-write).
    """
    # Get absolute path to src directory to mount for MMS
    src_dir = str(Path(__file__).parent.parent.absolute())
    
    for audio_filename in audio_filenames:
        task = None
        if progress:
            task = progress.add_task(f"  [cyan]Transcribe[/cyan] {audio_filename}", total=None)
        else:
            console.print(f"  [cyan]Transcribing[/cyan] [bold]{audio_filename}[/bold] using {transcriber.upper()}...")
        
        if transcriber == "mms":
            transcription_cmd = get_mms_command(audio_filename, language, mms_model)
        else:
            cmd_fn = get_whisper_command_gpu if use_gpu else get_whisper_command
            transcription_cmd = cmd_fn(audio_filename, language, model)

        docker_cmd = ["docker", "run", "--rm"]
        if use_gpu:
            docker_cmd += ["--gpus", "all"]
            
        docker_cmd += [
            "-v", f"{abs_output_dir}:/output",
        ]
        
        # If MMS, mount the src folder and HF cache
        if transcriber == "mms":
            hf_cache = str(Path.home() / ".cache" / "huggingface")
            os.makedirs(hf_cache, exist_ok=True)
            docker_cmd += [
                "-v", f"{src_dir}:/src:ro",
                "-v", f"{hf_cache}:/root/.cache/huggingface"
            ]
            
        docker_cmd += [docker_image] + transcription_cmd

        try:
            subprocess.run(docker_cmd, check=True, capture_output=True)
            if progress:
                progress.update(task, description=f"  [green]✓ Transcribed[/green] {audio_filename}", completed=1, total=1)
            else:
                stem = Path(audio_filename).stem
                console.print(f"  [green]✓ Transcript saved:[/green] {stem}.txt")
        except subprocess.CalledProcessError as e:
            if progress:
                progress.update(task, description=f"  [red]✗ Transcribe failed[/red] {audio_filename}", completed=1, total=1)
            console.print(f"  [red]✗ Transcription failed for {audio_filename}:[/red] {e.stderr.decode(errors='replace')}")


# ---------------------------------------------------------------------------
# AWS Transcribe
# ---------------------------------------------------------------------------

def start_aws_transcription(
    s3_audio_uri: str,
    job_name: str,
    language_code: str = "en-US",
    transcribe_client=None,
) -> str:
    """Start an AWS Transcribe job and return the job name."""
    transcribe_client.start_transcription_job(
        TranscriptionJobName=job_name,
        Media={"MediaFileUri": s3_audio_uri},
        MediaFormat=s3_audio_uri.rsplit(".", 1)[-1].lower(),
        LanguageCode=language_code,
    )
    return job_name


def poll_aws_transcription(job_name: str, transcribe_client) -> dict:
    """Poll until the job is COMPLETED or FAILED, then return the result."""
    with Status(f"[cyan]Waiting for Transcribe job [bold]{job_name}[/bold]...[/cyan]", console=console):
        while True:
            result = transcribe_client.get_transcription_job(TranscriptionJobName=job_name)
            status = result["TranscriptionJob"]["TranscriptionJobStatus"]
            if status == "COMPLETED":
                return result["TranscriptionJob"]
            elif status == "FAILED":
                raise RuntimeError(f"Transcription job {job_name} failed: {result['TranscriptionJob'].get('FailureReason')}")
            time.sleep(5)


def download_aws_transcript(transcript_uri: str, dest_path: str) -> None:
    """Download the transcript JSON from S3/HTTPS and write a clean .txt file."""
    import urllib.request
    with urllib.request.urlopen(transcript_uri) as response:
        data = json.loads(response.read())
    
    # Extract plain text from the Transcribe JSON response
    text = data["results"]["transcripts"][0]["transcript"]
    
    txt_path = Path(dest_path).with_suffix(".txt")
    txt_path.write_text(text, encoding="utf-8")
    console.print(f"  [green]✓ AWS Transcript saved:[/green] {txt_path.name}")


def run_aws_transcription(
    audio_s3_uris: list[str],
    dest_folder: str,
    transcribe_client,
    language_code: str = "en-US",
    unique_id: str = "job",
) -> None:
    """Submit and wait for AWS Transcribe jobs for a list of S3 audio URIs."""
    jobs = {}
    for i, uri in enumerate(audio_s3_uris):
        job_name = f"mediaconvert-transcribe-{unique_id}-{i}"
        console.print(f"  [cyan]Submitting AWS Transcribe:[/cyan] {Path(uri).name}")
        start_aws_transcription(uri, job_name, language_code, transcribe_client)
        jobs[job_name] = Path(uri).stem

    for job_name, stem in jobs.items():
        result = poll_aws_transcription(job_name, transcribe_client)
        uri = result["Transcript"]["TranscriptFileUri"]
        dest_path = os.path.join(dest_folder, f"{stem}.txt")
        download_aws_transcript(uri, dest_path)
