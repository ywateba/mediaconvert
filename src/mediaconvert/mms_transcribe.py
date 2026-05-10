import sys
import os
import argparse
import torch
from pathlib import Path
from transformers import pipeline

def format_timestamp(seconds: float, format_type: str = "srt") -> str:
    td = float(seconds)
    hours = int(td // 3600)
    minutes = int((td % 3600) // 60)
    secs = int(td % 60)
    millis = int((td % 1) * 1000)
    
    if format_type == "vtt":
        return f"{hours:02}:{minutes:02}:{secs:02}.{millis:03}"
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"

def create_srt_content(chunks):
    # Group words into segments for better readability (approx 10 words per segment)
    segments = []
    current_segment = []
    words_per_segment = 8
    
    for i in range(0, len(chunks), words_per_segment):
        batch = chunks[i : i + words_per_segment]
        start_time = batch[0]["timestamp"][0]
        end_time = batch[-1]["timestamp"][1]
        if end_time is None: end_time = start_time + 1.0
        
        text = " ".join([c["text"].strip() for c in batch])
        segments.append({
            "start": start_time,
            "end": end_time,
            "text": text
        })

    lines = []
    for i, seg in enumerate(segments):
        lines.append(f"{i+1}")
        lines.append(f"{format_timestamp(seg['start'])} --> {format_timestamp(seg['end'])}")
        lines.append(seg["text"])
        lines.append("")
    return "\n".join(lines)

def create_vtt_content(chunks):
    segments = []
    words_per_segment = 8
    for i in range(0, len(chunks), words_per_segment):
        batch = chunks[i : i + words_per_segment]
        start_time = batch[0]["timestamp"][0]
        end_time = batch[-1]["timestamp"][1]
        if end_time is None: end_time = start_time + 1.0
        text = " ".join([c["text"].strip() for c in batch])
        segments.append({"start": start_time, "end": end_time, "text": text})

    lines = ["WEBVTT", ""]
    for seg in segments:
        lines.append(f"{format_timestamp(seg['start'], 'vtt')} --> {format_timestamp(seg['end'], 'vtt')}")
        lines.append(seg["text"])
        lines.append("")
    return "\n".join(lines)

def main():
    parser = argparse.ArgumentParser(description="Transcribe audio using Meta MMS")
    parser.add_argument("audio_file", help="Path to the audio file")
    parser.add_argument("--language", default="eng", help="ISO 639-3 language code")
    parser.add_argument("--model", default="facebook/mms-1b-all", help="HuggingFace MMS model ID")
    parser.add_argument("--output_dir", default="/output", help="Directory to save the transcript")
    
    args = parser.parse_args()
    
    audio_path = Path(args.audio_file)
    if not audio_path.exists():
        print(f"Error: Audio file {audio_path} does not exist.")
        sys.exit(1)
        
    print(f"Loading MMS model '{args.model}' for language: {args.language}...")
    model_id = args.model
    
    device = 0 if torch.cuda.is_available() else -1
    print(f"Running on {'GPU' if device == 0 else 'CPU'}")
    
    try:
        transcriber = pipeline(
            "automatic-speech-recognition", 
            model=model_id, 
            model_kwargs={"target_lang": args.language, "ignore_mismatched_sizes": True},
            device=device
        )
        
        print(f"Transcribing {audio_path.name} with timestamps...")
        # Request word-level timestamps for SRT/VTT generation
        result = transcriber(str(audio_path), return_timestamps="word")
        
        transcript_text = result.get("text", "")
        chunks = result.get("chunks", [])
        
        if not transcript_text:
            print("Warning: Transcription resulted in empty text.")
        
        # 1. Save TXT
        txt_path = Path(args.output_dir) / f"{audio_path.stem}.txt"
        txt_path.write_text(transcript_text, encoding="utf-8")
        print(f"Text saved to {txt_path}")
        
        # 2. Save SRT and VTT if we have chunks
        if chunks:
            srt_content = create_srt_content(chunks)
            srt_path = Path(args.output_dir) / f"{audio_path.stem}.srt"
            srt_path.write_text(srt_content, encoding="utf-8")
            
            vtt_content = create_vtt_content(chunks)
            vtt_path = Path(args.output_dir) / f"{audio_path.stem}.vtt"
            vtt_path.write_text(vtt_content, encoding="utf-8")
            
            print(f"Subtitles saved to {srt_path} and {vtt_path}")
        else:
            print("Warning: No timestamp chunks found. Subtitles could not be generated.")
        
    except Exception as e:
        print(f"Failed to transcribe: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
