"""Run a local speech video through the real API after checking model readiness."""
import argparse
import json
from pathlib import Path
import subprocess
import time
import urllib.request


def get_json(url):
    with urllib.request.urlopen(url, timeout=15) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    args = parser.parse_args()
    if not args.video.is_file():
        parser.error("Video does not exist")
    config = get_json("http://localhost:8000/api/config")
    local = config.get("localLlm")
    if not local or config.get("billingEnabled"):
        raise SystemExit("Expected the local, billing-disabled evaluation profile")
    models = get_json("http://localhost:11434/api/tags")["models"]
    if local["model"] not in {m["name"] for m in models}:
        raise SystemExit(f"Download {local['model']} in Ollama before starting this test")
    artifacts = Path(__file__).resolve().parent / "artifacts"
    artifacts.mkdir(exist_ok=True)
    started = time.monotonic()
    response = subprocess.check_output([
        "curl", "--fail-with-body", "--silent", "--show-error",
        "http://localhost:8000/api/process", "-F", f"file=@{args.video.resolve()}",
        "-F", "acknowledged=true", "-F", "target_clips=1",
        "-F", "clip_min_seconds=15", "-F", "clip_max_seconds=30",
        "-F", "captions=true", "-F", "auto_hook=false",
    ], text=True)
    job = json.loads(response)
    job_id = job["job_id"]
    (artifacts / "smoke-job.json").write_text(json.dumps(job, indent=2))
    print(f"Job {job_id}", flush=True)
    previous = None
    while time.monotonic() - started < 1800:
        status = get_json(f"http://localhost:8000/api/status/{job_id}")
        (artifacts / "smoke-status.json").write_text(json.dumps(status, indent=2))
        state = status["status"]
        if state != previous:
            print(state, flush=True)
            previous = state
        if state in {"completed", "failed", "error", "cancelled"}:
            print(f"Elapsed: {time.monotonic() - started:.1f}s", flush=True)
            if state != "completed":
                raise SystemExit(f"Job {state}; inspect artifacts/smoke-status.json")
            subprocess.run([
                "curl", "--fail", "--silent", "--show-error",
                f"http://localhost:8000/api/jobs/{job_id}/download-all",
                "-o", str(artifacts / "smoke-clips.zip"),
            ], check=True)
            print(f"Export saved to {artifacts / 'smoke-clips.zip'}", flush=True)
            return
        time.sleep(5)
    raise SystemExit(f"Timed out waiting for {job_id}; job may still be running")


if __name__ == "__main__":
    main()
