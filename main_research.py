"""Main research script for anomaly detection pipeline execution."""
from pathlib import Path
from src.pipeline import run_all

if __name__ == "__main__":
    base = Path(__file__).resolve().parent
    cyber, embed = run_all(base)
    print("\n=== Cybersecurity Results ===")
    print(cyber.to_string(index=False))
    print("\n=== Embedded System Results ===")
    print(embed.to_string(index=False))
