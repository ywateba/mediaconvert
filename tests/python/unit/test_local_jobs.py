import pytest
from unittest.mock import patch, MagicMock, call
from pathlib import Path
import subprocess

from mediaconvert.local_jobs import get_docker_command, get_thumbnail_command, run_local_pipeline


# --- get_docker_command tests ---

class TestGetDockerCommand:
    def test_video_to_video_youtube_high(self):
        cmd = get_docker_command("video-to-video", "youtube-high", "test.mp4")
        assert cmd[0] == "ffmpeg"
        assert "slow" in cmd
        assert "18" in cmd
        assert "/output/test.mp4" in cmd

    def test_video_to_video_instagram_has_scale(self):
        cmd = get_docker_command("video-to-video", "instagram", "test.mp4")
        assert any("scale" in part for part in cmd)

    def test_video_to_video_custom_container(self):
        cmd = get_docker_command("video-to-video", None, "test.mov", {"container": "mkv"})
        assert "/output/test.mkv" in cmd

    def test_video_to_video_with_watermark(self):
        cmd = get_docker_command("video-to-video", "youtube-high", "test.mp4", watermark_filename="logo.png")
        # Should use -filter_complex for watermark overlay
        assert "-filter_complex" in cmd or "-vf" in cmd
        assert any("overlay" in part for part in cmd)

    def test_video_to_audio_all(self):
        cmd = get_docker_command("video-to-audio", "all", "video.mp4")
        assert cmd[0] == "ffmpeg"
        assert "/output/video.mp3" in cmd

    def test_video_to_audio_left_channel(self):
        cmd = get_docker_command("video-to-audio", "left-channel", "video.mp4")
        assert "0.1.0" in cmd

    def test_video_to_audio_right_channel(self):
        cmd = get_docker_command("video-to-audio", "right-channel", "video.mp4")
        assert "0.1.1" in cmd

    def test_video_to_audio_vocals_cpu(self):
        cmd = get_docker_command("video-to-audio", "vocals", "video.mp4", use_gpu=False)
        assert cmd[0] == "bash"
        assert "demucs" in cmd[2]
        assert "-d cpu" in cmd[2]
        assert "vocals.wav" in cmd[2]

    def test_video_to_audio_instrumental_gpu(self):
        cmd = get_docker_command("video-to-audio", "instrumental", "video.mp4", use_gpu=True)
        assert "cuda" in cmd[2]
        assert "no_vocals.wav" in cmd[2]

    def test_audio_to_audio_all(self):
        cmd = get_docker_command("audio-to-audio", "all", "audio.mp3")
        assert cmd[0] == "sox"
        assert "/output/audio.wav" in cmd

    def test_audio_to_audio_left_channel(self):
        cmd = get_docker_command("audio-to-audio", "left-channel", "audio.mp3")
        assert "remix" in cmd
        assert "1" in cmd

    def test_audio_to_audio_instrumental(self):
        cmd = get_docker_command("audio-to-audio", "instrumental", "audio.mp3", use_gpu=False)
        assert "no_vocals.wav" in cmd[2]

    def test_unsupported_job_type_returns_none(self):
        cmd = get_docker_command("unsupported-type", None, "test.mp4")
        assert cmd is None


# --- get_thumbnail_command tests ---

def test_get_thumbnail_command():
    cmd = get_thumbnail_command("video.mp4")
    assert cmd[0] == "ffmpeg"
    assert "-vframes" in cmd
    assert "1" in cmd
    assert "/output/video_thumbnail.jpg" in cmd


# --- run_local_pipeline tests ---

@patch("mediaconvert.local_jobs.subprocess.run")
@patch("mediaconvert.local_jobs.os.makedirs")
@patch("mediaconvert.local_jobs.resolve_input_files")
def test_run_local_pipeline_success(mock_resolve, mock_makedirs, mock_run):
    mock_file = MagicMock()
    mock_file.name = "test.mp4"
    mock_file.parent.resolve.return_value = Path("/input/dir")
    mock_resolve.return_value = [mock_file]

    run_local_pipeline(job_type="video-to-video", dest_folder="/output/dir")

    mock_run.assert_called()
    docker_cmd = mock_run.call_args[0][0]
    assert "docker" in docker_cmd
    assert "mediaconvert-local" in docker_cmd


@patch("mediaconvert.local_jobs.subprocess.run")
@patch("mediaconvert.local_jobs.os.makedirs")
@patch("mediaconvert.local_jobs.resolve_input_files")
def test_run_local_pipeline_with_gpu(mock_resolve, mock_makedirs, mock_run):
    mock_file = MagicMock()
    mock_file.name = "test.mp4"
    mock_file.parent.resolve.return_value = Path("/input/dir")
    mock_resolve.return_value = [mock_file]

    run_local_pipeline(job_type="video-to-video", dest_folder="/output/dir", use_gpu=True)

    docker_cmd = mock_run.call_args[0][0]
    assert "--gpus" in docker_cmd
    assert "all" in docker_cmd


@patch("mediaconvert.local_jobs.subprocess.run")
@patch("mediaconvert.local_jobs.os.makedirs")
@patch("mediaconvert.local_jobs.resolve_input_files")
def test_run_local_pipeline_with_watermark(mock_resolve, mock_makedirs, mock_run):
    mock_file = MagicMock()
    mock_file.name = "test.mp4"
    mock_file.parent.resolve.return_value = Path("/input/dir")
    mock_resolve.return_value = [mock_file]

    run_local_pipeline(
        job_type="video-to-video",
        dest_folder="/output/dir",
        watermark="/assets/logo.png",
    )

    docker_cmd = mock_run.call_args[0][0]
    assert "-v" in docker_cmd
    assert any("watermark" in arg for arg in docker_cmd)


@patch("mediaconvert.local_jobs.subprocess.run")
@patch("mediaconvert.local_jobs.os.makedirs")
@patch("mediaconvert.local_jobs.resolve_input_files")
def test_run_local_pipeline_with_thumbnail(mock_resolve, mock_makedirs, mock_run):
    mock_file = MagicMock()
    mock_file.name = "test.mp4"
    mock_file.parent.resolve.return_value = Path("/input/dir")
    mock_resolve.return_value = [mock_file]

    run_local_pipeline(
        job_type="video-to-video",
        dest_folder="/output/dir",
        generate_thumbnail=True,
    )

    # Should be called twice: main job + thumbnail
    assert mock_run.call_count == 2
    thumb_cmd = mock_run.call_args_list[1][0][0]
    assert "ffmpeg" in thumb_cmd


@patch("mediaconvert.local_jobs.resolve_input_files")
def test_run_local_pipeline_missing_dest(mock_resolve):
    with pytest.raises(ValueError, match="dest_folder must be provided"):
        run_local_pipeline(dest_folder=None)


@patch("mediaconvert.local_jobs.resolve_input_files", return_value=[])
def test_run_local_pipeline_no_files(mock_resolve):
    with pytest.raises(ValueError, match="No input files found"):
        run_local_pipeline(dest_folder="/output/dir")


@patch("mediaconvert.local_jobs.subprocess.run")
@patch("mediaconvert.local_jobs.os.makedirs")
@patch("mediaconvert.local_jobs.resolve_input_files")
def test_run_local_pipeline_subprocess_error(mock_resolve, mock_makedirs, mock_run, capsys):
    mock_file = MagicMock()
    mock_file.name = "test.mp4"
    mock_resolve.return_value = [mock_file]

    mock_run.side_effect = subprocess.CalledProcessError(1, "docker", stderr=b"ffmpeg error")

    # Should not raise — errors are caught and reported
    run_local_pipeline(job_type="video-to-video", dest_folder="/output/dir")
