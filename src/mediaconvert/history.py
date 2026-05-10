import json
import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any

HISTORY_FILE = Path("history.json")

def log_job_operation(input_file: str, operation_type: str, outputs: List[str], params: Dict[str, Any] = None):
    """
    Append an operation record to the history file.
    Ensures that we track which input file produced which output files.
    """
    record = {
        "timestamp": datetime.now().isoformat(),
        "input": str(input_file),
        "operation": operation_type,
        "outputs": [str(o) for o in outputs],
        "params": params or {}
    }
    
    history = []
    if HISTORY_FILE.exists():
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception:
            history = []
            
    history.append(record)
    
    # Keep last 1000 records
    if len(history) > 1000:
        history = history[-1000:]
        
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)

def get_history() -> List[Dict[str, Any]]:
    if not HISTORY_FILE.exists():
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []
