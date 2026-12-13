"""Generate a local TWA configuration for a real deployed studio."""
import argparse
import json
import re
from pathlib import Path
from urllib.request import urlopen

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("domain")
    args = parser.parse_args()
    domain = args.domain.lower()
    if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,63}", domain) or domain.endswith((".example.com", ".invalid", ".test")) or domain == "example.com":
        parser.error("Provide the actual public studio hostname")
    origin = "https://" + domain
    with urlopen(origin + "/manifest.webmanifest", timeout=15) as response:
        if response.geturl() != origin + "/manifest.webmanifest":
            raise RuntimeError("Unexpected manifest redirect")
        manifest = json.load(response)
    if manifest.get("name") != "OBITREND AI Video Studio":
        raise RuntimeError("Deployment does not identify the video studio")
    with urlopen(origin + "/android-icon.png", timeout=15) as response:
        if response.geturl() != origin + "/android-icon.png" or response.read(8) != b"\x89PNG\r\n\x1a\n":
            raise RuntimeError("Deployment requires a PNG Android icon")
    root = Path(__file__).resolve().parent
    config = json.loads((root / "twa-manifest.example.json").read_text())
    config.update(host=domain, iconUrl=origin+"/android-icon.png", webManifestUrl=origin+"/manifest.webmanifest")
    with (root / "twa-manifest.json").open("x") as output:
        json.dump(config, output, indent=2)
    print("Manifest prepared. Generate the Bubblewrap Gradle project before building.")

if __name__ == "__main__":
    main()
