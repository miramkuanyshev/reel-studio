#!/usr/bin/env python3
"""Turn one still into a short shot. CPU only: OpenCV bones, parallax, ffmpeg."""
from __future__ import annotations

import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import cv2
import numpy as np


def ease(p: float) -> float:
    p = min(1.0, max(0.0, p))
    return p * p * (3 - 2 * p)


def norm_pts(poly, w, h):
    return np.array([[x * w, y * h] for x, y in poly], np.float32)


def character_mask(im, box, excludes):
    h, w = im.shape[:2]
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    hue, sat, val = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    beige = (val > 145) & (sat < 165) & ((hue < 40) | (hue > 155))
    red = (hue < 16) & (sat > 55) & (val > 45)
    mask = ((beige | red).astype(np.uint8)) * 255
    x0, y0, x1, y1 = [int(v * s) for v, s in zip(box, (w, h, w, h))]
    window = np.zeros_like(mask)
    window[y0:y1, x0:x1] = 255
    mask = cv2.bitwise_and(mask, window)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=3)
    count, labels, stats, _ = cv2.connectedComponentsWithStats((mask > 0).astype(np.uint8), 8)
    if count > 1:
        keep = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        mask = np.where(labels == keep, 255, 0).astype(np.uint8)
    flood = mask.copy()
    cv2.floodFill(flood, np.zeros((h + 2, w + 2), np.uint8), (0, 0), 128)
    mask[flood == 0] = 255
    for poly in excludes:
        cut = np.zeros_like(mask)
        cv2.fillPoly(cut, [norm_pts(poly, w, h).astype(np.int32)], 255)
        mask[cut > 0] = 0
    return mask


def polygon_mask(shape, poly):
    h, w = shape[:2]
    out = np.zeros((h, w), np.uint8)
    if poly:
        cv2.fillPoly(out, [norm_pts(poly, w, h).astype(np.int32)], 255)
    return out


def split_parts(image, mask, parts):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    taken = np.zeros_like(mask)
    layers = []
    rest_index = None
    for spec in parts:
        if spec.get("rest"):
            rest_index = len(layers)
            layers.append(None)
            continue
        region = polygon_mask(image.shape, spec["polygon"])
        if spec.get("cut") == "polygon":
            part = region.copy()
        else:
            part = cv2.bitwise_and(mask, region)
        if spec.get("stroke"):
            a, b, thick = spec["stroke"]
            p1 = (int(a[0] * image.shape[1]), int(a[1] * image.shape[0]))
            p2 = (int(b[0] * image.shape[1]), int(b[1] * image.shape[0]))
            cv2.line(part, p1, p2, 255, int(thick), cv2.LINE_AA)
        part[taken > 0] = 0
        taken = cv2.bitwise_or(taken, part)
        ring = cv2.dilate(part, np.ones((3, 3), np.uint8))
        ring = cv2.bitwise_and(ring, mask)
        layers.append(cv2.bitwise_or(part, ring))
    if rest_index is None:
        raise SystemExit("one part must be rest: true, the body that stays")
    layers[rest_index] = cv2.bitwise_and(mask, cv2.bitwise_not(taken))
    return layers, taken


def find_eyes(im, head):
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    dark = ((gray < 95) & (head > 0)).astype(np.uint8) * 255
    dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, labels, stats, cents = cv2.connectedComponentsWithStats(dark, 8)
    found = []
    for i in range(1, count):
        area = stats[i, cv2.CC_STAT_AREA]
        if 6 <= area <= 280:
            found.append((area, cents[i]))
    found.sort(key=lambda item: -item[0])
    if len(found) < 2:
        return []
    pair = sorted(found[:4], key=lambda item: item[1][0])[:2]
    eyes = []
    for area, (x, y) in pair:
        r = max(4, int(math.sqrt(area)))
        eyes.append((float(x), float(y), r))
    return eyes


def sample_lid(im, head, x, y):
    h, w = head.shape
    x0, x1 = max(0, int(x) - 14), min(w, int(x) + 15)
    y0, y1 = max(0, int(y) - 14), min(h, int(y) + 15)
    patch = im[y0:y1, x0:x1]
    sel = (head[y0:y1, x0:x1] > 0) & (patch.mean(axis=2) > 150)
    if sel.sum() < 8:
        return (210, 205, 196)
    return tuple(int(v) for v in np.median(patch[sel], axis=0))


def part_motion(spec, t):
    period = float(spec.get("period", 3.0))
    phase = 2 * math.pi * (t / period) + float(spec.get("phase", 0))
    shake = float(spec.get("shake", 0))
    wave = math.sin(phase)
    if spec.get("one_way"):
        wave = max(0.0, wave)
        bob = float(spec.get("bob", 0)) * wave
    else:
        bob = float(spec.get("bob", 0)) * math.sin(phase + 0.4)
    angle = float(spec.get("rotate", 0)) * (wave + shake * math.sin(phase * 3))
    slide = float(spec.get("slide", 0)) * wave
    scale = 1 + float(spec.get("scale", 0)) * math.sin(phase)
    speed = abs(math.cos(phase) + 3 * shake * math.cos(phase * 3))
    return angle, bob, slide, scale, speed


def warp_part(image, part, pivot, angle, bob, slide, scale):
    h, w = part.shape
    matrix = cv2.getRotationMatrix2D(pivot, angle, scale)
    matrix[0, 2] += slide
    matrix[1, 2] += bob
    sprite = cv2.bitwise_and(image, image, mask=part)
    moved = cv2.warpAffine(sprite, matrix, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
    alpha = cv2.warpAffine(part, matrix, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
    return moved, alpha, matrix


def composite(base, sprite, alpha):
    a = cv2.GaussianBlur(alpha, (0, 0), 1.6).astype(np.float32) / 255.0
    a = a[:, :, None]
    return (base.astype(np.float32) * (1 - a) + sprite.astype(np.float32) * a).astype(np.uint8)


def camera_map(h, w, t, duration, camera, focus):
    p = ease(t / duration)
    # keep a little live drift after the push-in has settled
    live = math.sin(2 * math.pi * t / duration)
    zoom = 1 + float(camera.get("dolly", 0.04)) * p
    pan_x, pan_y = camera.get("pan", [0, 0])
    amp = float(camera.get("parallax", 12))
    fx, fy = focus
    ys, xs = np.mgrid[0:h, 0:w]
    depth = ys / h
    shift_x = (0.55 - depth) * amp * live + pan_x * p
    shift_y = (depth - 0.35) * amp * 0.35 * live + pan_y * p
    src_x = ((xs - shift_x) - fx) / zoom + fx
    src_y = ((ys - shift_y) - fy) / zoom + fy
    return src_x.astype(np.float32), src_y.astype(np.float32)


def add_glow(frame, t, glow):
    if not glow:
        return frame
    h, w = frame.shape[:2]
    cx, cy = glow["center"]
    cx, cy = cx * w, cy * h
    radius = float(glow.get("radius", 0.2)) * max(h, w)
    amount = float(glow.get("amount", 0.15))
    period = float(glow.get("period", 1.5))
    flicker = 0.65 + 0.35 * math.sin(2 * math.pi * t / period)
    ys, xs = np.mgrid[0:h, 0:w]
    dist = np.hypot(xs - cx, ys - cy) / radius
    fall = np.clip(1 - dist, 0, 1) ** 2
    heat = (fall * amount * flicker).astype(np.float32)
    out = frame.astype(np.float32)
    out[:, :, 2] += heat * 46
    out[:, :, 1] += heat * 24
    out[:, :, 0] += heat * 6
    return np.clip(out, 0, 255).astype(np.uint8)


def add_rain(frame, t, rain, seed=3):
    if not rain:
        return frame
    h, w = frame.shape[:2]
    x0, y0, x1, y1 = rain["rect"]
    x0, x1 = int(x0 * w), int(x1 * w)
    y0, y1 = int(y0 * h), int(y1 * h)
    rng = np.random.default_rng(seed)
    count = int(rain.get("count", 40))
    xs = rng.integers(x0, x1, count)
    ys = rng.random(count)
    speed = float(rain.get("speed", 0.55))
    out = frame.copy()
    for i in range(count):
        y = y0 + int(((ys[i] + t * speed) % 1) * (y1 - y0))
        x = int(xs[i] + 8 * math.sin(t * 2 + i))
        cv2.line(out, (x, y), (x - 2, y + 16), (210, 205, 190), 1, cv2.LINE_AA)
    return out


def bend(image, region, pivot, angle, bob, slide):
    """Move one region rigidly. The rest of the picture stays. The gap is filled."""
    if abs(angle) < 0.04 and abs(bob) < 0.3 and abs(slide) < 0.3:
        return image
    h, w = image.shape[:2]
    matrix = cv2.getRotationMatrix2D(pivot, angle, 1.0)
    matrix[0, 2] += slide
    matrix[1, 2] += bob
    inverse = cv2.invertAffineTransform(matrix)
    arrived = cv2.warpAffine(region, matrix, (w, h), flags=cv2.INTER_LINEAR)
    moved = cv2.warpAffine(
        image, inverse, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT
    )
    alpha = cv2.GaussianBlur(arrived, (0, 0), 1.1).astype(np.float32) / 255.0
    out = (
        moved.astype(np.float32) * alpha[:, :, None]
        + image.astype(np.float32) * (1 - alpha[:, :, None])
    ).astype(np.uint8)
    gap = ((region > 128) & (arrived < 80)).astype(np.uint8) * 255
    gap = cv2.dilate(gap, np.ones((3, 3), np.uint8))
    if int(gap.sum()) > 0:
        out = cv2.inpaint(out, gap, 3, cv2.INPAINT_TELEA)
    return out


def stamp(base, sprite, alpha, pivot, angle, slide, bob):
    """Put a part back on top, so the pencil cannot slip under the page."""
    h, w = base.shape[:2]
    matrix = cv2.getRotationMatrix2D(pivot, angle, 1.0)
    matrix[0, 2] += slide
    matrix[1, 2] += bob
    moved = cv2.warpAffine(sprite, matrix, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
    moved_a = cv2.warpAffine(alpha, matrix, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
    cover = np.clip(moved_a.astype(np.float32) / 255.0, 0, 1)
    cover = np.where(cover > 0.55, 1.0, cover)
    cover = cover[:, :, None]
    return (base.astype(np.float32) * (1 - cover) + moved.astype(np.float32) * cover).astype(np.uint8)


def scratch_audio(speeds, fps, path):
    sr = 48000
    audio = np.zeros(int((len(speeds) / fps) * sr), np.float32)
    rng = np.random.default_rng(1)
    for i, speed in enumerate(speeds):
        a = int(i / fps * sr)
        b = int((i + 1) / fps * sr)
        n = b - a
        if n <= 0:
            continue
        env = 0.012 + 0.045 * min(1.0, speed / 3)
        audio[a:b] += rng.normal(0, 1, n).astype(np.float32) * env
    fade = int(0.05 * sr)
    audio[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    audio[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    with wave.open(str(path), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())


def render(scene, preview=False):
    root = Path(scene["__root"])
    image = cv2.imread(str(root / scene["image"]))
    if image is None:
        raise SystemExit(f"cannot read {scene['image']}")
    h, w = image.shape[:2]
    char = scene["character"]
    mask = character_mask(image, char["box"], char.get("exclude", []))
    parts = scene["parts"]
    part_masks, taken = split_parts(image, mask, parts)
    head_index = next(i for i, spec in enumerate(parts) if spec["name"] == "head")
    head_mask = part_masks[head_index]
    if scene.get("eyes"):
        eyes = []
        for x, y, r in scene["eyes"]:
            px = x * w if x <= 1 else x
            py = y * h if y <= 1 else y
            pr = r * w if r <= 1 else r
            eyes.append((float(px), float(py), max(4, int(pr))))
    else:
        eyes = find_eyes(image, head_mask)
    duration = float(scene.get("duration", 5))
    fps = int(scene.get("fps", 30))
    frames = max(2, int(round(duration * fps)))
    focus = scene.get("camera", {}).get("focus", [0.5, 0.58])
    focus = (focus[0] * w, focus[1] * h)
    out_path = root / scene["output"]
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if preview:
        color = np.zeros_like(image)
        palette = [(40, 70, 180), (50, 160, 70), (40, 40, 210), (180, 120, 30)]
        for part, tint in zip(part_masks, palette):
            color[part > 0] = tint
        mix = cv2.addWeighted(image, 0.55, color, 0.45, 0)
        for x, y, r in eyes:
            cv2.circle(mix, (int(x), int(y)), r + 3, (255, 0, 255), 2)
        small = cv2.resize(mix, (420, int(420 * h / w)))
        cv2.imwrite(str(out_path.parent / "parts.jpg"), small)

    arm_index = next(i for i, spec in enumerate(parts) if spec["name"] == "arm")
    arm_spec = parts[arm_index]
    if arm_spec.get("mask") == "stroke" and arm_spec.get("stroke"):
        arm_mask = np.zeros((h, w), np.uint8)
        a, b, thick = arm_spec["stroke"]
        p1 = (int(a[0] * w), int(a[1] * h))
        p2 = (int(b[0] * w), int(b[1] * h))
        cv2.line(arm_mask, p1, p2, 255, max(int(thick) * 3, 28), cv2.LINE_AA)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        dark = ((gray < 90) & (arm_mask > 0)).astype(np.uint8) * 255
        dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(dark, 8)
        if count > 1:
            keep = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
            dark = np.where(labels == keep, 255, 0).astype(np.uint8)
        arm_mask = cv2.dilate(dark, np.ones((3, 3), np.uint8))
    else:
        arm_mask = part_masks[arm_index]
    arm_hole = cv2.dilate(arm_mask, np.ones((3, 3), np.uint8))
    plate_image = cv2.inpaint(image, arm_hole, 3, cv2.INPAINT_TELEA)
    arm_sprite = cv2.bitwise_and(image, image, mask=arm_mask)
    encode = None
    if not preview:
        encode = subprocess.Popen(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
                "-r", str(fps), "-i", "-",
                "-an", str(out_path.with_suffix(".video.mp4")),
            ],
            stdin=subprocess.PIPE,
        )

    speeds = []
    want = {0, 5, 16, int(2.15 * fps)}
    for i in range(frames):
        if preview and i not in want:
            continue
        t = i / fps
        every = float(scene.get("blink", {}).get("every", 2.4))
        hold = float(scene.get("blink", {}).get("hold", 0.1))
        blink = (t % every) > (every - hold)
        plate = close_eyes(plate_image, eyes) if blink and eyes else plate_image
        canvas = plate
        arm_speed = 0.0
        arm_pose = None
        for spec, part in zip(parts, part_masks):
            if spec.get("rest") or spec.get("over"):
                continue
            angle, bob, slide, scale, speed = part_motion(spec, t)
            pivot = (float(spec["pivot"][0]) * w, float(spec["pivot"][1]) * h)
            canvas = bend(canvas, part, pivot, angle, bob, slide)
        for spec in parts:
            if not spec.get("over"):
                continue
            angle, bob, slide, scale, speed = part_motion(spec, t)
            arm_speed = speed
            pivot = (float(spec["pivot"][0]) * w, float(spec["pivot"][1]) * h)
            canvas = stamp(canvas, arm_sprite, arm_mask, pivot, angle, slide, bob)
            arm_pose = (angle, slide, bob)
        canvas = add_glow(canvas, t, scene.get("glow"))
        canvas = add_rain(canvas, t, scene.get("rain"))
        src_x, src_y = camera_map(h, w, t, duration, scene.get("camera", {}), focus)
        canvas = cv2.remap(canvas, src_x, src_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        speeds.append(arm_speed)
        if preview and i in want:
            cv2.imwrite(str(out_path.parent / f"frame_{i:03d}.jpg"), canvas)
        elif encode is not None:
            encode.stdin.write(canvas.tobytes())
    if preview:
        print(json.dumps({"preview": True, "eyes": eyes, "frames": frames}))
        return
    encode.stdin.close()
    if encode.wait() != 0:
        raise SystemExit("ffmpeg video encode failed")
    audio = out_path.with_suffix(".wav")
    if scene.get("scratch", True):
        scratch_audio(speeds, fps, audio)
        subprocess.check_call(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(out_path.with_suffix(".video.mp4")),
                "-i", str(audio),
                "-filter:v", "scale=1080:1920,format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart",
                str(out_path),
            ]
        )
    else:
        subprocess.check_call(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(out_path.with_suffix(".video.mp4")),
                "-filter:v", "scale=1080:1920,format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-an", "-movflags", "+faststart", str(out_path),
            ]
        )
    print(json.dumps({"output": str(out_path), "frames": frames, "eyes": len(eyes)}))


def main():
    path = Path(sys.argv[1])
    scene = json.loads(path.read_text())
    scene["__root"] = str(path.parent)
    render(scene, preview="--preview" in sys.argv)


if __name__ == "__main__":
    main()
