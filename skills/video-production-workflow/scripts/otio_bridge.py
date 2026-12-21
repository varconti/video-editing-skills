#!/usr/bin/env python3
"""Export or recheck a film.py straight cut. Scene media paths are relative to the
plan unless absolute. sourceIn is an optional zero-based frame offset. Embedded
camera audio stays out of the edit. Repeat --stem for each full-length PCM file.
"""
import argparse
from fractions import Fraction
from functools import lru_cache
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
import film
from film import require
try:
    import opentimelineio as otio
except ImportError:
    sys.exit("Run this script with the Python environment containing OpenTimelineIO.")

RT = otio.opentime.RationalTime


def span(start, count, rate):
    return otio.opentime.TimeRange(RT(start, rate), RT(count, rate))


def probe(path, *args):
    require(path.is_file(), f"Missing local media: {path}")
    proc = subprocess.run(["ffprobe", "-v", "error", "-protocol_whitelist", "file",
                           *args, str(path)], text=True, capture_output=True)
    require(not proc.returncode and not proc.stderr.strip(), f"{path}: {proc.stderr.strip()}")
    return proc.stdout


@lru_cache(maxsize=None)
def inspect(path, kind, rate, size):
    """Decode once per distinct source. Check every video PTS or count PCM samples."""
    info = json.loads(probe(path, "-show_entries",
        "stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,time_base,"
        "sample_rate,sample_aspect_ratio,start_pts,nb_frames,duration_ts:"
        "stream_tags=timecode:format_tags=timecode:stream_side_data=rotation", "-of", "json"))
    streams = info["streams"]
    selected = [s for s in streams if s["codec_type"] == kind]
    require(len(selected) == 1, f"{path}: expected one {kind} stream")
    s = selected[0]
    for section in [info["format"], *streams]:
        tc = section.get("tags", {}).get("timecode", "00:00:00:00")
        require(tc in ("00:00:00:00", "00:00:00;00"), f"{path}: nonzero media timecode")
    require(s.get("start_pts", 0) == 0, f"{path}: nonzero stream start")
    opts = ("-of", "default=noprint_wrappers=1:nokey=1")
    if kind == "audio":
        require(len(streams) == 1 and s["codec_name"].startswith("pcm_") and
                int(s["sample_rate"]) == rate, f"{path}: expected {rate} Hz PCM audio only")
        samples = probe(path, "-select_streams", "a:0", "-show_entries", "frame=nb_samples", *opts)
        return sum(map(int, samples.splitlines())), False
    require((s["width"], s["height"]) == size and s.get("sample_aspect_ratio", "1:1") == "1:1"
            and not any(d.get("rotation") for d in s.get("side_data_list", [])),
            f"{path}: expected unrotated square-pixel {size} video")
    require(Fraction(s["avg_frame_rate"]) == Fraction(s["r_frame_rate"]) == rate,
            f"{path}: expected constant {rate} fps")
    step = Fraction(s["time_base"]) * rate
    pts = probe(path, "-select_streams", "v:0", "-show_entries", "frame=pts", *opts).splitlines()
    require(pts and all(int(p) * step.numerator == i * step.denominator for i, p in enumerate(pts)),
            f"{path}: timestamps do not align to a zero-based {rate} fps grid")
    require(int(s.get("nb_frames", len(pts))) == len(pts) and
            ("duration_ts" not in s or int(s["duration_ts"]) * step == len(pts)),
            f"{path}: decoded frame count differs from stream duration")
    return len(pts), any(t["codec_type"] == "audio" for t in streams)


def linked_clip(name, path, available, trim, metadata):
    ref = otio.schema.ExternalReference(target_url=path.as_uri(), available_range=available)
    return otio.schema.Clip(name=name, media_reference=ref, source_range=trim, metadata={"film": metadata})


def assemble(plan, base, stems):
    fps, size = film.rate(plan["fps"]), tuple(plan["size"])
    rate, hz = float(fps), plan["sampleRate"]
    meta = dict(fps=str(fps), size=list(size), sampleRate=hz)
    timeline = otio.schema.Timeline(name=f'{plan["project"]} {plan["version"]}',
                                    global_start_time=RT(0, rate), metadata={"film": meta})
    video = otio.schema.Track(name="V1", kind=otio.schema.TrackKind.Video)
    timeline.tracks.append(video)
    ignored = []
    for row in plan["scenes"]:
        sid, first, length = row["id"], row.get("sourceIn", 0), row["frames"]
        media = row.get("media")
        require(isinstance(media, str) and media.strip(), f"{sid}: missing media path")
        require(film.integer(first), f"{sid}: sourceIn must be a nonnegative integer")
        path = (base / media).resolve()
        count, audio = inspect(path, "video", fps, size)
        require(first + length <= count, f"{sid}: need {first + length} frames, found {count} in {path}")
        if audio:
            ignored.append(sid)
        tags = {key: row[key] for key in ("id", "source") if key in row}
        video.append(linked_clip(row["name"], path, span(0, count, rate), span(first, length, rate), tags))
    require(len(set(stems)) == len(stems), "Duplicate stem")
    for i, path in enumerate(stems, 1):
        samples, _ = inspect(path, "audio", hz, ())
        require(samples == plan["samples"], f'{path}: {samples} samples, expected {plan["samples"]}')
        audio = otio.schema.Track(name=f"A{i} {path.stem}", kind=otio.schema.TrackKind.Audio)
        # The last sample can extend a fraction past picture. Trim on the exact frame boundary.
        audio.append(linked_clip(path.stem, path, span(0, samples, hz),
                                 span(0, plan["frames"], rate), {"samples": samples}))
        timeline.tracks.append(audio)
    return timeline, ignored


def readback(timeline, expected, plan):
    require(expected.is_equivalent_to(timeline),
            "OTIO differs from the plan or supplied stems. Check clip order, trims, media and metadata.")
    meta = timeline.metadata["film"]
    rate = float(film.rate(meta["fps"]))
    require(timeline.duration().rate == rate and timeline.duration().value == plan["frames"],
            "Timeline duration or rate changed")
    cuts = []
    for clip in timeline.tracks[0]:
        placement = clip.range_in_parent()
        start, end = placement.start_time, placement.end_time_exclusive()
        require(all(t.rate == rate and t.value.is_integer() for t in (start, end, clip.source_range.start_time)),
                "Nonintegral clip boundary or wrong rate")
        cuts.append(dict(clip.metadata["film"], start=int(start.value), end=int(end.value),
                         sourceIn=int(clip.source_range.start_time.value), url=clip.media_reference.target_url))
    result = dict(fps=meta["fps"], size=list(meta["size"]), cuts=cuts)
    result.update(film.check_readback(plan, result))
    result["stems"] = [dict(track=t.name, url=t[0].media_reference.target_url,
                            samples=int(t[0].available_range().duration.value)) for t in timeline.audio_tracks()]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "check"))
    parser.add_argument("plan", type=Path)
    parser.add_argument("timeline", type=Path, help="New .otio for export, bridge-generated .otio for check")
    parser.add_argument("--stem", action="append", default=[], type=Path, help="Full-length PCM file, in track order")
    args = parser.parse_args()
    try:
        path = args.timeline
        require(path.suffix.lower() == ".otio", "Expected an .otio file")
        if args.action == "export":
            require(not path.exists() and not path.is_symlink(), f"Output already exists: {path}")
        else:
            require(path.is_file(), f"Missing OTIO: {path}")
        plan = film.build(film.read_json(args.plan))
        timeline, ignored = assemble(plan, args.plan.absolute().parent, [p.resolve() for p in args.stem])
        if args.action == "export":
            payload = otio.core.serialize_json_to_string(timeline)
            readback(otio.core.deserialize_json_from_string(payload), timeline, plan)
            with path.open("x", encoding="utf-8") as handle:
                handle.write(payload)
        result = readback(otio.core.deserialize_json_from_file(str(path)), timeline, plan)
        result.update(embeddedAudioIgnored=ignored, review=plan["review"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, RuntimeError, KeyError, AttributeError, IndexError,
            ArithmeticError, otio.exceptions.OTIOError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
