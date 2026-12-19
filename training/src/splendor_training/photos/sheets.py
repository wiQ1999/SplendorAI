"""Cuts separate cards, nobles and tokens out of photos taken from above."""

import argparse
from pathlib import Path

import cv2
import numpy as np
from splendor_photos.images import Image, Points
from splendor_photos.reader import decode

from splendor_training.photos.components import PIXELS_PER_MM

_SMALLEST = 0.004
"""Share of the photo that a part must cover."""
_WORKING_SIDE = 1600


def cut_sheet(photo: Image) -> list[Image]:
    """Finds the parts on a plain background, in reading order, upright or reversed."""
    scale = min(1.0, _WORKING_SIDE / max(photo.shape[:2]))
    small = cv2.resize(photo, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    found = [_corners(outline) / scale for outline in _outlines(small.astype(np.uint8))]
    if not found:
        return []
    row = float(np.median([_sides(corners)[1] for corners in found]))
    found.sort(
        key=lambda c: (round(float(c[:, 1].mean()) / row), float(c[:, 0].mean()))
    )
    return [_upright(photo, corners.astype(np.float32)) for corners in found]


def _outlines(photo: Image) -> list[Points]:
    colors = cv2.cvtColor(photo, cv2.COLOR_BGR2LAB).astype(np.float32)
    edge = max(4, min(photo.shape[:2]) // 60)
    border = [colors[:edge], colors[-edge:], colors[:, :edge], colors[:, -edge:]]
    background = np.median(np.vstack([b.reshape(-1, 3) for b in border]), axis=0)
    distance = np.linalg.norm(colors - background, axis=2)
    distance = np.clip(distance * 2, 0, 255).astype(np.uint8)
    _, mask = cv2.threshold(distance, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    outlines, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    smallest = _SMALLEST * photo.shape[0] * photo.shape[1]
    return [
        cv2.convexHull(outline).reshape(-1, 2).astype(np.float32)
        for outline in outlines
        if cv2.contourArea(outline) > smallest
    ]


def _corners(outline: Points) -> Points:
    """Follows the perspective when the outline has four clear corners."""
    length = cv2.arcLength(outline, True)
    for accuracy in (0.02, 0.03, 0.04, 0.05):
        shape = cv2.approxPolyDP(outline, accuracy * length, True)
        if len(shape) == 4:
            return shape.reshape(4, 2).astype(np.float32)
    return cv2.boxPoints(cv2.minAreaRect(outline)).astype(np.float32)


def _sides(corners: Points) -> tuple[float, float]:
    """Average width and height of corners that go around the shape."""
    lengths = np.linalg.norm(np.roll(corners, -1, axis=0) - corners, axis=1)
    return float(lengths[0] + lengths[2]) / 2, float(lengths[1] + lengths[3]) / 2


def _upright(photo: Image, corners: Points) -> Image:
    if cv2.contourArea(corners, oriented=True) < 0:
        corners = corners[::-1].copy()
    first = int(corners.sum(axis=1).argmin())
    corners = np.roll(corners, -first, axis=0)
    width, height = _sides(corners)
    if width > 1.1 * height:
        corners = np.roll(corners, 1, axis=0)
        width, height = height, width
    size = (round(88 * PIXELS_PER_MM * width / height), 88 * PIXELS_PER_MM)
    target = np.array(
        [[0, 0], [size[0], 0], [size[0], size[1]], [0, size[1]]], np.float32
    )
    transform = cv2.getPerspectiveTransform(corners.astype(np.float32), target)
    return cv2.warpPerspective(photo, transform, size, flags=cv2.INTER_AREA).astype(
        np.uint8
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("photos", type=Path, help="folder with photos")
    parser.add_argument("out", type=Path, help="folder for the separate pictures")
    options = parser.parse_args()
    options.out.mkdir(parents=True, exist_ok=True)
    for path in sorted(options.photos.iterdir()):
        for i, picture in enumerate(cut_sheet(decode(path.read_bytes()))):
            _, data = cv2.imencode(".png", picture)
            (options.out / f"{path.stem}-{i:02}.png").write_bytes(data.tobytes())


if __name__ == "__main__":
    main()
