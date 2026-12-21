import argparse
import csv
import hashlib
import json
import math
import shutil
import subprocess
from pathlib import Path

PROFILES = ("african-drama", "african-action", "comedy", "cartoon", "football")
RIGHTS = {"owned-and-cleared", "licensed-for-training"}


def prepare(manifest, source, output, profile):
    source = source.resolve(strict=True)
    if output.exists():
        raise ValueError("Use a new output directory")
    if output.resolve().is_relative_to(source):
        raise ValueError("Output must be separate from original footage")
    groups, hashes, clips = {}, set(), []
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("profile") not in PROFILES:
                raise ValueError("Unknown or missing profile")
            if row["profile"] != profile:
                continue
            if row.get("rights") not in RIGHTS:
                raise ValueError("Footage not cleared for model training")
            group, split = row["source_group"].strip(), row["split"].strip()
            caption = row["caption"].strip()
            if not group or split not in {"train", "holdout"} or not caption or len(caption.splitlines()) != 1:
                raise ValueError("Each selected row needs group, valid split and one caption line")
            if groups.setdefault(group, split) != split:
                raise ValueError("A source group cannot appear in both splits")
            relative = Path(row["file"])
            if relative.is_absolute():
                raise ValueError("Only paths relative to the private source folder are accepted")
            clip = (source / relative).resolve(strict=True)
            if not clip.is_relative_to(source) or not clip.is_file() or clip.suffix.lower() != ".mp4":
                raise ValueError("Clip must be an MP4 inside the private source folder")
            with clip.open("rb") as data:
                digest = hashlib.file_digest(data, "sha256").hexdigest()
            if digest in hashes:
                raise ValueError("Duplicate clip bytes")
            hashes.add(digest)
            probe = subprocess.run(
                ["ffprobe", "-v", "error", "-select_streams", "v:0",
                 "-show_entries", "stream=width,height,duration", "-of", "json", str(clip)],
                capture_output=True, check=True, text=True, timeout=30,
            )
            streams = json.loads(probe.stdout)["streams"]
            if not streams:
                raise ValueError("MP4 is missing a video stream")
            video = streams[0]
            seconds = float(video.get("duration", "nan"))
            if not math.isfinite(seconds) or not 3 <= seconds <= 8 or video["width"] <= video["height"]:
                raise ValueError("Pilot clips must be landscape and 3 to 8 seconds long")
            clips.append((split, clip, caption))
    counts = {split: sum(item[0] == split for item in clips) for split in ("train", "holdout")}
    if not all(counts.values()):
        raise ValueError("Need a cleared train clip and a separate held-out clip")
    for split in counts:
        directory = output / split
        (directory / "videos").mkdir(parents=True)
        paths, captions = [], []
        for i, (_, clip, caption) in enumerate(item for item in clips if item[0] == split):
            relative = f"videos/{i:05d}.mp4"
            shutil.copyfile(clip, directory / relative)
            paths.append(relative)
            captions.append(caption)
        (directory / "videos.txt").write_text("\n".join(paths) + "\n", encoding="utf-8")
        (directory / "prompt.txt").write_text("\n".join(captions) + "\n", encoding="utf-8")
    (output / "finetrainers.json").write_text(json.dumps({"datasets": [{
        "data_root": str((output / "train").resolve()), "dataset_type": "video",
        "video_resolution_buckets": [[49, 480, 832]], "reshape_mode": "bicubic",
    }]}, indent=2) + "\n", encoding="utf-8")
    return counts


def main():
    parser = argparse.ArgumentParser(description="Prepare a private, offline OBITREND training dataset")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--profile", required=True, choices=PROFILES)
    args = parser.parse_args()
    try:
        print(json.dumps(prepare(args.manifest, args.source, args.output, args.profile)))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Dataset not staged: {exc}\n")


if __name__ == "__main__":
    main()
