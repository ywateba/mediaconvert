import os
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn

from mediaconvert.inputs import resolve_input_files
from mediaconvert.history import log_job_operation
from mediaconvert.settings import JOB_TYPES
from mediaconvert.transcribe import AUDIO_OUTPUT_JOB_TYPES, run_local_transcription

DOCKER_IMAGE = "mediaconvert-local"
console = Console()


def _demucs_command(in_name: str, stem: str, preset: str, use_gpu: bool) -> list[str]:
    """Build a bash demucs command for vocal/instrumental separation."""
    device = "cuda" if use_gpu else "cpu"
    target_stem = "vocals" if preset == "vocals" else "no_vocals"
    return [
        "bash", "-c",
        f'demucs --two-stems vocals -n htdemucs -d {device} -o /output/demucs_tmp "{in_name}" && '
        f'mv "/output/demucs_tmp/htdemucs/{stem}/{target_stem}.wav" "/output/{stem}.wav" && '
        f"rm -rf /output/demucs_tmp"
    ]


def get_docker_command(
    job_type: str,
    preset: str | None,
    input_filename: str,
    output_settings: dict | None = None,
    use_gpu: bool = False,
    watermark_filename: str | None = None,
) -> list[str] | None:
    """Map job_type + preset to a local Docker tool command."""
    stem = Path(input_filename).stem
    in_name = f"/input/{input_filename}"

    if job_type == "video-to-video":
        output_ext = ".mp4"
        if output_settings and "container" in output_settings:
            output_ext = f".{output_settings['container'].lower()}"
        out_name = f"/output/{stem}{output_ext}"

        vcodec, acodec = "libx264", "aac"

        # Build video filter chain
        vf_parts = []
        if preset == "instagram":
            vf_parts.append("scale=-1:1080")
        if watermark_filename:
            vf_parts.append(
                f"movie=/watermark/{watermark_filename}[wm];[in][wm]overlay=10:10[out]"
            )
        vf = ",".join(vf_parts) if vf_parts else None

        preset_params = {
            "youtube-high":   ["-preset", "slow", "-crf", "18", "-b:a", "192k"],
            "youtube-medium": ["-preset", "fast", "-crf", "23", "-b:a", "128k"],
            "facebook":       ["-preset", "fast", "-crf", "23", "-b:a", "128k"],
            "youtube-low":    ["-preset", "veryfast", "-crf", "28", "-b:a", "96k"],
            "instagram":      ["-preset", "fast", "-crf", "23", "-b:a", "128k"],
        }
        extra = preset_params.get(preset or "", [])
        cmd = ["ffmpeg", "-y", "-i", in_name, "-c:v", vcodec] + extra + ["-c:a", acodec]
        if vf:
            cmd += ["-vf", vf] if "[out]" not in vf else ["-filter_complex", vf]
        cmd.append(out_name)
        return cmd

    elif job_type == "video-to-audio":
        out_name = f"/output/{stem}.mp3"
        if preset in ("vocals", "instrumental"):
            return _demucs_command(in_name, stem, preset, use_gpu)
        elif preset == "left-channel":
            return ["ffmpeg", "-y", "-i", in_name, "-map_channel", "0.1.0", out_name]
        elif preset == "right-channel":
            return ["ffmpeg", "-y", "-i", in_name, "-map_channel", "0.1.1", out_name]
        else:  # "all" or None
            return ["ffmpeg", "-y", "-i", in_name, "-q:a", "0", "-map", "a", out_name]

    elif job_type == "audio-to-audio":
        out_name = f"/output/{stem}.wav"
        if preset in ("vocals", "instrumental"):
            return _demucs_command(in_name, stem, preset, use_gpu)
        elif preset == "left-channel":
            return ["sox", in_name, out_name, "remix", "1"]
        elif preset == "right-channel":
            return ["sox", in_name, out_name, "remix", "2"]
        else:  # "all" or None
            return ["sox", in_name, out_name]

    return None


def get_thumbnail_command(input_filename: str) -> list[str]:
    """Generate an ffmpeg command to extract a thumbnail at the 1-second mark."""
    stem = Path(input_filename).stem
    in_name = f"/input/{input_filename}"
    out_name = f"/output/{stem}_thumbnail.jpg"
    return ["ffmpeg", "-y", "-i", in_name, "-ss", "00:00:01", "-vframes", "1", "-q:v", "2", out_name]


def _build_docker_run(
    abs_input: str,
    abs_dest: str,
    use_gpu: bool,
    watermark_dir: str | None,
    command: list[str],
) -> list[str]:
    """Construct the full `docker run` command."""
    docker_cmd = ["docker", "run", "--rm"]
    if use_gpu:
        docker_cmd += ["--gpus", "all"]
    docker_cmd += ["-v", f"{abs_input}:/input", "-v", f"{abs_dest}:/output"]
    if watermark_dir:
        docker_cmd += ["-v", f"{watermark_dir}:/watermark"]
    docker_cmd.append(DOCKER_IMAGE)
    return docker_cmd + command


def _process_file(
    file_path: Path,
    job_type: str,
    preset: str | None,
    abs_dest: str,
    output_settings: dict | None,
    use_gpu: bool,
    watermark: str | None,
    generate_thumbnail: bool,
    progress: Progress,
    transcribe: bool = False,
    language: str = "en",
    whisper_model: str = "base",
    transcriber: str = "whisper",
    mms_model: str = "facebook/mms-1b-all",
) -> None:
    """Process a single file — run the main command, optional thumbnail, optional transcription."""
    filename = file_path.name
    abs_input = str(file_path.parent.resolve())

    watermark_dir = str(Path(watermark).parent.resolve()) if watermark else None
    watermark_filename = Path(watermark).name if watermark else None

    command = get_docker_command(
        job_type, preset, filename, output_settings, use_gpu, watermark_filename
    )
    if not command:
        console.print(f"[yellow]⚠ Unsupported combination: job_type={job_type!r}, preset={preset!r}. Skipping.[/yellow]")
        return

    task = progress.add_task(f"[cyan]{filename}[/cyan]", total=None)

    docker_cmd = _build_docker_run(abs_input, abs_dest, use_gpu, watermark_dir, command)
    try:
        console.print(f"  [dim]Executing Docker command for {filename}...[/dim]")
        subprocess.run(docker_cmd, check=True, capture_output=True)
        progress.update(task, description=f"[green]✓ {filename}[/green]", completed=1, total=1)
        
        # Log main operation
        stem = Path(filename).stem
        main_out = None
        if job_type == "video-to-video":
            ext = f".{output_settings['container'].lower()}" if output_settings and "container" in output_settings else ".mp4"
            main_out = str(Path(abs_dest) / f"{stem}{ext}")
        elif job_type == "video-to-audio":
            main_out = str(Path(abs_dest) / f"{stem}.mp3")
        elif job_type == "audio-to-audio":
            main_out = str(Path(abs_dest) / f"{stem}.wav")
            
        if main_out:
            log_job_operation(str(file_path), job_type, [main_out], {"preset": preset})
            
    except subprocess.CalledProcessError as e:
        progress.update(task, description=f"[red]✗ {filename}[/red]", completed=1, total=1)
        console.print(f"[red]Error processing {filename}:[/red] {e.stderr.decode(errors='replace')}")
        return

    if generate_thumbnail and job_type in ("video-to-video", "video-to-audio"):
        thumb_cmd = get_thumbnail_command(filename)
        thumb_docker = _build_docker_run(abs_input, abs_dest, False, None, thumb_cmd)
        try:
            console.print(f"  [dim]Executing Docker command for thumbnail generation...[/dim]")
            subprocess.run(thumb_docker, check=True, capture_output=True)
            console.print(f"  [dim]Thumbnail generated for {filename}[/dim]")
            log_job_operation(str(file_path), "thumbnail", [str(Path(abs_dest) / f"{Path(filename).stem}_thumbnail.jpg")])
        except subprocess.CalledProcessError as e:
            console.print(f"  [yellow]Warning: Thumbnail failed for {filename}:[/yellow] {e.stderr.decode(errors='replace')}")

    # Transcription: whisper runs on the audio output file already in abs_dest
    if transcribe and job_type in AUDIO_OUTPUT_JOB_TYPES:
        stem = Path(filename).stem
        # Determine the audio output filename produced by the main command
        audio_out = f"{stem}.mp3" if job_type == "video-to-audio" else f"{stem}.wav"
        if preset in ("vocals", "instrumental"):
            audio_out = f"{stem}.wav"  # demucs always outputs wav
        run_local_transcription(
            audio_filenames=[audio_out],
            abs_output_dir=abs_dest,
            use_gpu=use_gpu,
            language=language,
            model=whisper_model,
            mms_model=mms_model,
            transcriber=transcriber,
            progress=progress,
        )
        # Log transcription
        audio_stem = Path(audio_out).stem
        log_job_operation(str(file_path), "transcribe", [
            str(Path(abs_dest) / f"{audio_stem}.txt"),
            str(Path(abs_dest) / f"{audio_stem}.srt"),
            str(Path(abs_dest) / f"{audio_stem}.vtt")
        ], {"transcriber": transcriber, "language": language})


def run_local_pipeline(
    job_type: str = JOB_TYPES[0],
    preset: str | None = None,
    input_folder: str | None = None,
    input_filter: str = "*",
    input_files: list[str] | None = None,
    dest_folder: str | None = None,
    output_settings: dict | None = None,
    use_gpu: bool = False,
    watermark: str | None = None,
    generate_thumbnail: bool = False,
    transcribe: bool = False,
    language: str = "en",
    whisper_model: str = "base",
    transcriber: str = "whisper",
    mms_model: str = "facebook/mms-1b-all",
) -> None:
    if not dest_folder:
        raise ValueError("dest_folder must be provided for local jobs.")

    files = resolve_input_files(input_folder, input_filter, input_files)
    if not files:
        raise ValueError("No input files found.")

    os.makedirs(dest_folder, exist_ok=True)
    abs_dest = str(Path(dest_folder).resolve())

    console.print(Panel(
        f"[bold cyan]Local MediaConvert[/bold cyan]\n"
        f"Job: [green]{job_type}[/green] | Preset: [green]{preset or 'default'}[/green] | "
        f"Files: [yellow]{len(files)}[/yellow] | GPU: {'[green]Yes[/green]' if use_gpu else '[dim]No[/dim]'} | "
        f"Transcribe: {'[green]Yes[/green]' if transcribe else '[dim]No[/dim]'}",
        expand=False,
    ))

    max_workers = min(len(files), os.cpu_count() or 1)
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(
                    _process_file,
                    fp, job_type, preset, abs_dest, output_settings,
                    use_gpu, watermark, generate_thumbnail, progress,
                    transcribe, language, whisper_model, transcriber, mms_model,
                ): fp
                for fp in files
            }
            for future in as_completed(futures):
                exc = future.exception()
                if exc:
                    console.print(f"[red]Unexpected error: {exc}[/red]")

    console.print("[bold green]✓ All done![/bold green]")
