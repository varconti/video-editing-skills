#!/usr/bin/env python3
"""Inspect a rendered video or audio file with FFprobe and FFmpeg."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import subprocess


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"


def number(value):
    """Return a finite float, including for a rational like 30000/1001."""
    try:
        parsed = float(Fraction(value))
    except (OverflowError, TypeError, ValueError, ZeroDivisionError):
        return None
    return parsed if math.isfinite(parsed) else None


def positive(value):
    parsed = number(value)
    if parsed is None or parsed <= 0:
        raise argparse.ArgumentTypeError("expected a finite positive number")
    return parsed


def finite(value):
    parsed = number(value)
    if parsed is None:
        raise argparse.ArgumentTypeError("expected a finite number")
    return parsed


def dimensions(value):
    match = re.fullmatch(r"([1-9]\d*)[xX]([1-9]\d*)", value)
    if not match:
        raise argparse.ArgumentTypeError("expected dimensions like 1080x1920")
    return [int(part) for part in match.groups()]


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("media", type=Path, help="local rendered audio or video file")
    parser.add_argument("--expect-size", type=dimensions, metavar="WIDTHxHEIGHT",
                        help="encoded dimensions, before any display rotation")
    parser.add_argument("--expect-fps", type=positive, help="average fps (decimal or rational)")
    parser.add_argument("--expect-duration", type=positive, help="container duration in seconds")
    parser.add_argument("--duration-tolerance", type=positive, default=0.1,
                        help="maximum allowed duration difference in seconds (default 0.1)")
    parser.add_argument("--expect-video-codec", help="FFprobe codec name, e.g. h264")
    parser.add_argument("--expect-audio-codec", help="FFprobe codec name, e.g. aac")
    parser.add_argument("--expect-audio-channels", type=int, help="first audio track channel count")
    parser.add_argument("--require-audio", action="store_true")
    parser.add_argument("--max-true-peak", type=finite, metavar="DBTP")
    parser.add_argument("--black-seconds", type=positive, default=0.5)
    parser.add_argument("--freeze-seconds", type=positive, default=1.0)
    parser.add_argument("--silence-seconds", type=positive, default=0.7)
    parser.add_argument("--silence-db", type=finite, default=-50.0)
    args = parser.parse_args()
    if args.expect_audio_channels is not None and args.expect_audio_channels < 1:
        parser.error("--expect-audio-channels must be at least 1")
    if args.silence_db > 0:
        parser.error("--silence-db must be at most 0")
    return args


def run(command):
    process = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", check=False)
    if process.returncode:
        details = "\n".join(process.stderr.strip().splitlines()[-8:])
        raise RuntimeError(f"{command[0]} exited with {process.returncode}. {details}")
    return process


def stream_info(stream):
    keys = ("index", "codec_type", "codec_name", "width", "height", "pix_fmt",
            "avg_frame_rate", "r_frame_rate", "color_range", "color_space",
            "color_transfer", "color_primaries", "sample_rate", "channels",
            "channel_layout", "start_time", "duration")
    info = {key: stream[key] for key in keys if key in stream}
    info["attached_picture"] = bool(stream.get("disposition", {}).get("attached_pic"))
    rotation = next((side["rotation"] for side in stream.get("side_data_list", [])
                     if "rotation" in side), None)
    if rotation is not None:
        info["display_rotation_degrees"] = rotation
    return info


def timecode(seconds):
    sign = "-" if seconds < 0 else ""
    minutes, remainder = divmod(round(abs(seconds) * 1000), 60_000)
    hours, minutes = divmod(minutes, 60)
    seconds, millis = divmod(remainder, 1000)
    return f"{sign}{hours:02}:{minutes:02}:{seconds:02}.{millis:03}"


def extract_intervals(log):
    findings = []
    pending = {}
    event_pattern = re.compile(rf"\b(black|freeze|silence)_(start|end):\s*({NUMBER})")
    filter_line = re.compile(r"^\[(?:Parsed_)?(?:blackdetect|freezedetect|silencedetect)(?:_\d+)? @ ")

    def add(kind, start, end):
        findings.append({
            "kind": kind,
            "start_seconds": start,
            "end_seconds": end,
            "start_timecode": timecode(start),
            "end_timecode": timecode(end) if end is not None else None,
        })

    for line in log.splitlines():
        if not filter_line.match(line):
            continue
        for kind, edge, value in event_pattern.findall(line):
            timestamp = float(value)
            if edge == "start":
                pending[kind] = timestamp
            elif kind in pending:
                add(kind, pending.pop(kind), timestamp)
    for kind, start in pending.items():
        add(kind, start, None)
    return sorted(findings, key=lambda item: (item["start_seconds"], item["kind"]))


def loudness(log):
    summary_line = re.search(r"^\[(?:Parsed_)?ebur128(?:_\d+)? @ [^\]]+\] Summary:\s*$",
                             log, re.M)
    summary = log[summary_line.end():] if summary_line else ""
    integrated = re.search(rf"^\s*I:\s*({NUMBER})\s+LUFS", summary, re.M)
    true_peak = re.search(rf"^\s*Peak:\s*({NUMBER}|-inf)\s+dB(?:FS|TP)", summary, re.M)
    peak_text = true_peak[1] if true_peak else None
    return {
        "integrated_lufs": float(integrated[1]) if integrated else None,
        "true_peak_dbtp": number(peak_text),
        "true_peak_negative_infinity": peak_text == "-inf",
    }


def expectations(args, video, audio, duration, measured_audio):
    result = []

    def add(name, expected, actual, match):
        if expected is not None:
            result.append({"name": name, "expected": expected, "actual": actual, "match": match})

    size = [video.get("width"), video.get("height")] if video else None
    fps = number(video.get("avg_frame_rate"))
    add("encoded_size", args.expect_size, size, args.expect_size == size)
    if args.expect_fps is not None:
        add("average_fps", args.expect_fps, fps,
            fps is not None and abs(fps - args.expect_fps) <= 0.001)
    if args.expect_duration is not None:
        add("duration_seconds", args.expect_duration, duration,
            duration is not None and abs(duration - args.expect_duration) <= args.duration_tolerance)
    add("video_codec", args.expect_video_codec, video.get("codec_name"),
        args.expect_video_codec == video.get("codec_name"))
    add("audio_codec", args.expect_audio_codec, audio.get("codec_name"),
        args.expect_audio_codec == audio.get("codec_name"))
    add("audio_channels", args.expect_audio_channels, audio.get("channels"),
        args.expect_audio_channels == audio.get("channels"))
    if args.require_audio:
        add("audio_present", True, bool(audio), bool(audio))
    if args.max_true_peak is not None:
        peak = measured_audio.get("true_peak_dbtp")
        negative_infinity = measured_audio.get("true_peak_negative_infinity", False)
        add("maximum_true_peak_dbtp", args.max_true_peak, "-inf" if negative_infinity else peak,
            negative_infinity or (peak is not None and peak <= args.max_true_peak))
    return result


def check(path, args, report):
    probe = json.loads(run([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file",
        "-show_format", "-show_streams", "-of", "json", str(path),
    ]).stdout)
    streams = [stream_info(stream) for stream in probe.get("streams", [])]
    video = next((stream for stream in streams if stream.get("codec_type") == "video"
                  and not stream["attached_picture"]), {})
    audio = next((stream for stream in streams if stream.get("codec_type") == "audio"), {})
    container = probe.get("format", {})
    duration = number(container.get("duration"))
    report.update({
        "container": container.get("format_name"),
        "duration_seconds": duration,
        "streams": streams,
        "scanned_video_index": video.get("index"),
        "scanned_audio_index": audio.get("index"),
        "scan_thresholds": {
            "black_seconds": args.black_seconds,
            "freeze_seconds": args.freeze_seconds,
            "silence_seconds": args.silence_seconds,
            "silence_db": args.silence_db,
        },
    })
    if not (video or audio):
        raise RuntimeError("No audio stream or non-cover-art video stream to scan")

    command = ["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-loglevel", "info",
               "-xerror", "-protocol_whitelist", "file", "-i", str(path)]
    if video:
        command += ["-map", f"0:{video['index']}", "-vf",
                    f"blackdetect=d={args.black_seconds},"
                    f"freezedetect=n=-60dB:d={args.freeze_seconds}"]
    if audio:
        command += ["-map", f"0:{audio['index']}", "-af",
                    f"silencedetect=n={args.silence_db}dB:d={args.silence_seconds},"
                    "ebur128=peak=true:framelog=verbose"]
    log = run(command + ["-abort_on", "empty_output_stream", "-f", "null", "-"]).stderr
    measured_audio = loudness(log) if audio else {}
    expected = expectations(args, video, audio, duration, measured_audio)
    findings = extract_intervals(log)
    report.update({
        "status": "expectation_mismatch" if any(not item["match"] for item in expected)
                  else "scan_completed",
        "review_intervals": findings,
        "audio_measurement": measured_audio or None,
        "expectations": expected,
    })
    return 1 if report["status"] == "expectation_mismatch" else 0


def main():
    args = arguments()
    report = {"file": str(args.media)}
    try:
        path = args.media.resolve(strict=True)
        if not path.is_file():
            raise ValueError("Expected a local file")
        report["file"] = str(path)
        exit_code = check(path, args, report)
    except (OSError, RuntimeError, ValueError) as error:
        report.update({"status": "scan_incomplete", "error": str(error)})
        exit_code = 2
    print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
