FROM pytorch/pytorch:2.1.0-cuda11.8-cudnn8-runtime

# Install system dependencies
RUN apt-get update && apt-get install -y \
    ffmpeg \
    sox \
    libsox-fmt-all \
    && rm -rf /var/lib/apt/lists/*

# Install demucs (AI source separation) and openai-whisper (transcription)
RUN pip install --no-cache-dir demucs openai-whisper

# Default working directory inside the container
WORKDIR /workdir

CMD ["bash"]
