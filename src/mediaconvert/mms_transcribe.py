import sys
import os
import argparse
from pathlib import Path
from transformers import pipeline

def main():
    parser = argparse.ArgumentParser(description="Transcribe audio using Meta MMS")
    parser.add_argument("audio_file", help="Path to the audio file")
    parser.add_argument("--language", default="eng", help="ISO 639-3 language code")
    parser.add_argument("--model", default="facebook/mms-1b-all", help="HuggingFace MMS model ID")
    parser.add_argument("--output_dir", default="/output", help="Directory to save the transcript")
    
    args = parser.parse_args()
    
    audio_path = Path(args.audio_file)
    if not audio_path.exists():
        print(f"Error: {audio_path} does not exist.")
        sys.exit(1)
        
    print(f"Loading MMS model '{args.model}' for language: {args.language}...")
    model_id = args.model
    
    try:
        # Load the pipeline and the language adapter
        transcriber = pipeline(
            "automatic-speech-recognition", 
            model=model_id, 
            model_kwargs={"target_lang": args.language, "ignore_mismatched_sizes": True}
        )
        
        # Ensure adapter is correctly set
        transcriber.model.load_adapter(args.language)
        transcriber.tokenizer.set_target_lang(args.language)
        
        print(f"Transcribing {audio_path.name}...")
        result = transcriber(str(audio_path))
        
        transcript_text = result.get("text", "")
        
        # Save to output directory
        out_path = Path(args.output_dir) / f"{audio_path.stem}.txt"
        out_path.write_text(transcript_text, encoding="utf-8")
        
        print(f"Transcription saved to {out_path}")
        
    except Exception as e:
        print(f"Failed to transcribe: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
