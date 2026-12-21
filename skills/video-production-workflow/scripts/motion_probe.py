#!/usr/bin/env python3
"""Meça o movimento aparente de regiões texturizadas em um único plano local."""
import argparse
import json
import math
import os
from pathlib import Path

try:
    import cv2 as cv
    import numpy as np
except ImportError as err:
    raise SystemExit("Instale numpy e opencv-python-headless no ambiente Python em uso.") from err


MIN_POINTS = 6


def corners(image, roi):
    x, y, w, h = roi
    height, width = image.shape
    if x < 0 or y < 0 or min(w, h) < 1 or x+w > width or y+h > height:
        raise ValueError(f"Região {roi} fora da imagem {width}×{height}.")
    points = cv.goodFeaturesToTrack(image[y:y+h, x:x+w], 400, 0.01, 5)
    if points is None:
        return np.empty((0, 2), dtype=np.float32)
    return points.reshape(-1, 2) + np.array([x, y], dtype=np.float32)


def fit(previous, current, points, row):
    """Mantenha só o conjunto original que sobrevive à ida, volta e RANSAC."""
    target, ok, error = cv.calcOpticalFlowPyrLK(previous, current, points, None)
    back, back_ok, _ = cv.calcOpticalFlowPyrLK(current, previous, target, None)
    height, width = current.shape
    keep = (ok.ravel().astype(bool) & back_ok.ravel().astype(bool)
            & (error.ravel() < 25) & (np.linalg.norm(points - back, axis=1) < 1.5)
            & ((target >= 0) & (target < [width, height])).all(axis=1))
    a, b = points[keep], target[keep]
    row.update(candidates=len(points), matches=len(a))
    if len(a) < max(MIN_POINTS, 0.35 * len(points)):
        row["status"] = "lost_or_cut"
        return None
    matrix, mask = cv.estimateAffinePartial2D(a, b, method=cv.RANSAC, ransacReprojThreshold=2)
    if matrix is None or not np.isfinite(matrix).all():
        row["status"] = "no_model"
        return None
    good = mask.ravel().astype(bool)
    old, new = a[good], b[good]
    row["inliers"] = len(new)
    if len(new) < max(MIN_POINTS, 0.60 * len(a)):
        row["status"] = "weak_consensus"
        return None
    residual = old @ matrix[:, :2].T + matrix[:, 2] - new
    median = float(np.median(np.linalg.norm(residual, axis=1)))
    support = len(new) / len(points) * min(1.0, len(new) / 20)
    row.update(confidence=support / (1 + median), residual_px=median)
    return matrix, new


class Track:
    def __init__(self, roi):
        self.roi = roi
        x, y, w, h = roi
        self.center = np.array([x+(w-1)/2, y+(h-1)/2])
        self.rows = []
        self.failed = False

    def add(self, index, time, previous, current):
        last = self.rows[-1] if self.rows else None
        row = dict(frame=index, time_s=time, status="untracked", confidence=None)
        self.rows.append(row)
        if self.failed:
            return
        if last is None:
            self.points = corners(current, self.roi)
            row.update(candidates=len(self.points))
            if len(self.points) < MIN_POINTS:
                row.update(status="insufficient_texture", confidence=0)
                self.failed = True
                return
            row.update(status="origin", x=self.center[0], y=self.center[1],
                       scale=1.0, rotation_deg=0.0)
            return
        result = fit(previous, current, self.points, row)
        if result is None:
            row["confidence"] = 0
            self.failed = True
            return
        matrix, self.points = result
        a, b = matrix[:, 0]
        new = matrix[:, :2] @ self.center + matrix[:, 2]
        dx, dy = new - self.center
        self.center = new
        dt = time - last["time_s"]
        vx, vy = dx/dt, dy/dt
        angle = math.degrees(math.atan2(b, a))
        scale = last["scale"] * math.hypot(a, b)
        row.update(status="ok", x=new[0], y=new[1], dx=dx, dy=dy,
                   scale=scale, scale_per_s=(scale-last["scale"])/dt,
                   rotation_deg=last["rotation_deg"]+angle, rotation_deg_s=angle/dt,
                   step_px=math.hypot(dx, dy), dt_s=dt, vx_px_s=vx, vy_px_s=vy,
                   speed_px_s=math.hypot(vx, vy))
        if "dt_s" in last:
            # As velocidades médias estão nos pontos médios dos intervalos.
            gap = (dt + last["dt_s"]) / 2
            ax, ay = (vx-last["vx_px_s"])/gap, (vy-last["vy_px_s"])/gap
            row.update(ax_px_s2=ax, ay_px_s2=ay, acceleration_px_s2=math.hypot(ax, ay),
                       speed_change_px_s2=(row["speed_px_s"]-last["speed_px_s"])/gap,
                       scale_per_s2=(row["scale_per_s"]-last["scale_per_s"])/gap,
                       rotation_deg_s2=(row["rotation_deg_s"]-last["rotation_deg_s"])/gap)

    def report(self):
        return dict(roi=self.roi, complete=not self.failed, frames=self.rows)


def probe(args):
    if not args.video.is_file() or args.start < 0 or args.frames < 2:
        raise ValueError("Use um vídeo local, início ≥ 0 e pelo menos dois quadros.")
    # Restrinja a leitura a arquivos, inclusive em contêineres com URLs internas.
    os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "protocol_whitelist;file"
    clip = cv.VideoCapture(str(args.video.resolve()), cv.CAP_FFMPEG)
    previous = prev_time = None
    try:
        if not clip.isOpened():
            raise ValueError("O FFmpeg não conseguiu abrir o vídeo.")
        # Decodifique em ordem. Seek por fps pode selecionar o quadro errado em VFR.
        for index in range(args.start + args.frames):
            if not clip.grab():
                raise ValueError(f"Quadro {index} indisponível. Confira o recorte e a mídia.")
            if index < args.start:
                continue
            ok, frame = clip.retrieve()
            if not ok:
                raise ValueError(f"Falha de leitura no quadro {index}.")
            time = clip.get(cv.CAP_PROP_POS_MSEC) / 1000
            if not math.isfinite(time) or (prev_time is not None and time <= prev_time):
                raise ValueError(f"Tempo inválido ou repetido no quadro {index}. Confira os PTS.")
            gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
            if previous is None:
                h, w = gray.shape
                regions = {"fundo": args.fundo, "objeto": args.objeto}
                if not any(regions.values()):
                    regions = {"quadro": [0, 0, w, h]}
                tracks = {name: Track(roi) for name, roi in regions.items() if roi}
            elif gray.shape != previous.shape:
                raise ValueError("O tamanho da imagem mudou. Separe os planos.")
            for track in tracks.values():
                track.add(index, time, previous, gray)
            previous, prev_time = gray, time
    finally:
        clip.release()
    return dict(source=args.video.name, width=w, height=h, start=args.start, count=args.frames,
                method="screen similarity, LK forward/backward + RANSAC",
                tracks={name: track.report() for name, track in tracks.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--start", type=int, default=0, help="primeiro quadro, base zero")
    parser.add_argument("--frames", type=int, required=True, help="quantidade de quadros no plano")
    for name in ("fundo", "objeto"):
        parser.add_argument("--" + name, nargs=4, type=int, metavar=("X", "Y", "W", "H"),
                            help="retângulo inicial em pixels")
    parser.add_argument("-o", "--output", type=Path, help="novo JSON, padrão stdout")
    args = parser.parse_args()
    try:
        result = probe(args)
        data = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2)
        if args.output:
            with args.output.open("x", encoding="utf-8") as out:
                print(data, file=out)
        else:
            print(data)
        return 0 if all(track["complete"] for track in result["tracks"].values()) else 1
    except (OSError, ValueError, cv.error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
