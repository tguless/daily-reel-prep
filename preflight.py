"""Check a local reel and its review evidence. No network or publishing."""
import argparse
import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(record, *keys):
    require(isinstance(record, dict), "Expected a JSON object")
    for key in keys:
        require(isinstance(record.get(key), str) and record[key].strip(), "Missing " + key)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)],
        stdout=subprocess.PIPE, check=True, timeout=45)
    return json.loads(result.stdout)["streams"]


def check_audio(path, include_video=False):
    options = ["ffmpeg", "-v", "error", "-xerror", "-i", str(path)]
    if include_video:
        options.extend(["-map", "0:v:0", "-f", "null", "-"])
    options.extend(["-map", "0:a:0", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"])
    pcm = subprocess.run(options, check=True, stdout=subprocess.PIPE, timeout=180)
    require(any(pcm.stdout), "Silent audio in " + path.name)


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check(video, settings):
    root = video.parent

    def asset(name):
        file = (root / name).resolve(strict=True)
        require(file.is_relative_to(root) and file != video and file.is_file()
                and file.stat().st_size > 0, "Check campaign asset " + name)
        return file

    require(video.suffix.lower() == ".mp4", "Expected an MP4")
    proof = load(root / "reel-proof.json")
    fields(proof, "campaignId", "sha256", "reviewedAt", "narration", "voiceId", "model",
           "voiceSourceId", "musicSourceId", "musicFit", "voiceFile", "musicFile", "method")
    require(digest(video) == proof["sha256"], "Hash mismatch. Review this exact file.")
    reviewed = datetime.fromisoformat(proof["reviewedAt"].replace("Z", "+00:00"))
    require(reviewed.tzinfo is not None, "Review time needs a time zone")
    for key in ("mutedHookChecked", "motionChecked", "heardNarration", "heardMusic", "fadeChecked"):
        require(proof.get(key) is True, "Playback review required for " + key)

    narrator = load(settings)["narrator"]
    for key in ("voiceId", "model"):
        require(proof[key] == narrator[key], "Narrator mismatch for " + key)
    voice, music = asset(proof["voiceFile"]), asset(proof["musicFile"])
    require(digest(voice) != digest(music), "Use distinct audio stems")
    check_audio(voice)
    check_audio(music)

    if proof["method"] == "mockslicer":
        pages = proof["pages"]
        require(isinstance(pages, list) and pages, "Missing pages")
        jobs = set()
        for page in pages:
            fields(page, "jobId", "animationId", "export", "clip")
            require(page["jobId"] not in jobs and type(page["pageCount"]) is int
                    and page["pageCount"] == 1, "Use a separate job for each page")
            jobs.add(page["jobId"])
            ids = page["galleryAssetIds"]
            require(isinstance(ids, list) and ids and all(isinstance(i, str) and i.strip()
                                                         for i in ids), "Missing asset IDs")
            require(asset(page["export"]).suffix.lower() in (".html", ".zip"), "Check export")
            require(any(s["codec_type"] == "video" for s in inspect(asset(page["clip"]))),
                    "Missing page video")
    else:
        require(proof["method"] == "artlist", "Unknown production method")
        fields(proof, "generationId", "cinematicReason")

    streams = inspect(video)
    visual, = [s for s in streams if s["codec_type"] == "video"]
    audio, = [s for s in streams if s["codec_type"] == "audio"]
    require(visual["codec_name"] == "h264" and visual["pix_fmt"] == "yuv420p"
            and visual["height"] > visual["width"] and int(visual["nb_frames"]) > 1,
            "Expected portrait H.264 yuv420p video with multiple frames")
    require(audio["codec_name"] == "aac" and int(audio["sample_rate"]) == 48000,
            "Expected AAC at 48 kHz")
    duration = float(visual["duration"])
    require(duration > 0 and float(audio["duration"]) > 0
            and abs(duration - float(audio["duration"])) < 0.25, "Check stream lengths")
    check_audio(video, include_video=True)
    print("Checks passed:", visual["width"], "x", visual["height"], duration, "seconds")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--hash", action="store_true", help="Only print the SHA-256 digest")
    parser.add_argument("--settings", type=Path, default=Path("local/settings.json"))
    args = parser.parse_args()
    try:
        path = args.video.resolve(strict=True)
        if args.hash:
            print(digest(path))
        else:
            check(path, args.settings)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(1, "Preflight failed: " + str(error) + "\n")
