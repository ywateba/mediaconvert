import pytest
from unittest.mock import patch, MagicMock, call
from mediaconvert.transcribe import (
    get_whisper_command,
    get_whisper_command_gpu,
    run_local_transcription,
    start_aws_transcription,
    poll_aws_transcription,
    download_aws_transcript,
    run_aws_transcription,
)


# --- get_whisper_command ---

def test_get_whisper_command_default():
    cmd = get_whisper_command("audio.wav")
    assert cmd[0] == "whisper"
    assert "/output/audio.wav" in cmd
    assert "--language" in cmd
    assert "en" in cmd
    assert "--model" in cmd
    assert "base" in cmd
    assert "--device" in cmd
    assert "cpu" in cmd


def test_get_whisper_command_custom_language_and_model():
    cmd = get_whisper_command("track.mp3", language="fr", model="medium")
    assert "fr" in cmd
    assert "medium" in cmd


def test_get_whisper_command_gpu():
    cmd = get_whisper_command_gpu("audio.wav")
    assert "cuda" in cmd
    assert "cpu" not in cmd


# --- run_local_transcription ---

@patch("mediaconvert.transcribe.subprocess.run")
def test_run_local_transcription_success(mock_run):
    run_local_transcription(
        audio_filenames=["audio.wav"],
        abs_output_dir="/output",
        use_gpu=False,
        language="en",
        model="base",
    )
    mock_run.assert_called_once()
    docker_cmd = mock_run.call_args[0][0]
    assert "docker" in docker_cmd
    assert "mediaconvert-local" in docker_cmd
    assert "whisper" in docker_cmd


@patch("mediaconvert.transcribe.subprocess.run")
def test_run_local_transcription_gpu(mock_run):
    run_local_transcription(
        audio_filenames=["audio.wav"],
        abs_output_dir="/output",
        use_gpu=True,
    )
    docker_cmd = mock_run.call_args[0][0]
    assert "--gpus" in docker_cmd
    assert "cuda" in docker_cmd


@patch("mediaconvert.transcribe.subprocess.run")
def test_run_local_transcription_subprocess_error(mock_run, capsys):
    import subprocess
    mock_run.side_effect = subprocess.CalledProcessError(1, "docker", stderr=b"whisper error")
    # Should not raise — errors are caught and printed
    run_local_transcription(audio_filenames=["audio.wav"], abs_output_dir="/output")


# --- AWS Transcribe ---

def test_start_aws_transcription():
    mock_client = MagicMock()
    job_name = start_aws_transcription(
        "s3://bucket/audio.wav", "test-job", "en-US", mock_client
    )
    assert job_name == "test-job"
    mock_client.start_transcription_job.assert_called_once_with(
        TranscriptionJobName="test-job",
        Media={"MediaFileUri": "s3://bucket/audio.wav"},
        MediaFormat="wav",
        LanguageCode="en-US",
    )


def test_poll_aws_transcription_success():
    mock_client = MagicMock()
    mock_client.get_transcription_job.side_effect = [
        {"TranscriptionJob": {"TranscriptionJobStatus": "IN_PROGRESS"}},
        {"TranscriptionJob": {
            "TranscriptionJobStatus": "COMPLETED",
            "Transcript": {"TranscriptFileUri": "https://example.com/transcript.json"}
        }},
    ]
    with patch("mediaconvert.transcribe.time.sleep"):
        result = poll_aws_transcription("test-job", mock_client)
    assert result["TranscriptionJobStatus"] == "COMPLETED"


def test_poll_aws_transcription_failure():
    mock_client = MagicMock()
    mock_client.get_transcription_job.return_value = {
        "TranscriptionJob": {
            "TranscriptionJobStatus": "FAILED",
            "FailureReason": "Unsupported format",
        }
    }
    with patch("mediaconvert.transcribe.time.sleep"):
        with pytest.raises(RuntimeError, match="failed"):
            poll_aws_transcription("test-job", mock_client)


@patch("urllib.request.urlopen")
def test_download_aws_transcript(mock_urlopen, tmp_path):
    import json
    transcript_data = {"results": {"transcripts": [{"transcript": "Hello world"}]}}
    mock_urlopen.return_value.__enter__.return_value.read.return_value = json.dumps(transcript_data).encode()

    dest = tmp_path / "audio.txt"
    download_aws_transcript("https://example.com/transcript.json", str(dest))

    assert dest.read_text() == "Hello world"


@patch("mediaconvert.transcribe.poll_aws_transcription")
@patch("mediaconvert.transcribe.start_aws_transcription")
@patch("mediaconvert.transcribe.download_aws_transcript")
def test_run_aws_transcription(mock_download, mock_start, mock_poll):
    mock_poll.return_value = {
        "TranscriptionJobStatus": "COMPLETED",
        "Transcript": {"TranscriptFileUri": "https://example.com/transcript.json"},
    }
    mock_client = MagicMock()

    run_aws_transcription(
        audio_s3_uris=["s3://bucket/audio.wav"],
        dest_folder="/output",
        transcribe_client=mock_client,
        language_code="en-US",
        unique_id="abc123",
    )

    mock_start.assert_called_once()
    mock_poll.assert_called_once()
    mock_download.assert_called_once()
