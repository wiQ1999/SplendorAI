"""Backgrounds and the flaws of real photos."""

import cv2
import numpy as np
from numpy.typing import NDArray
from splendor_photos.images import Image

type Random = np.random.Generator


def table_surface(rng: Random, side: int) -> Image:
    """A plain, wooden, woven or busy surface."""
    color = rng.uniform(15, 235, 3) * rng.uniform(0.6, 1.0)
    surface = np.full((side, side, 3), color, np.float32)
    surface += _clouds(rng, side, int(rng.integers(2, 12)))[..., None] * rng.uniform(
        2, 30
    )
    kind = rng.integers(4)
    if kind == 1:
        grain = rng.normal(0, 1, (side, int(rng.integers(3, 12)))).astype(np.float32)
        grain = cv2.resize(grain, (side, side), interpolation=cv2.INTER_CUBIC)
        surface += grain[..., None] * rng.uniform(4, 20)
    elif kind == 2:
        lines = np.sin(np.arange(side) * rng.uniform(0.2, 1.2)) * rng.uniform(3, 15)
        surface += (lines[:, None] + lines[None])[..., None].astype(np.float32)
    elif kind == 3:
        for _ in range(int(rng.integers(3, 25))):
            corners = rng.integers(0, side, (int(rng.integers(3, 6)), 2))
            tone = tuple(rng.uniform(0, 255, 3))
            cv2.fillPoly(surface, [corners.astype(np.int32)], tone, cv2.LINE_AA)
    surface += rng.normal(0, rng.uniform(0, 6), surface.shape)
    return np.clip(surface, 0, 255).astype(np.uint8)


def random_part(rng: Random, picture: Image, size: tuple[int, int]) -> Image:
    """Any part of a picture, possibly mirrored, scaled to the given size."""
    height, width = picture.shape[:2]
    share = rng.uniform(0.4, 1.0)
    part_height, part_width = int(height * share), int(width * share)
    top = int(rng.integers(height - part_height + 1))
    left = int(rng.integers(width - part_width + 1))
    part = picture[top : top + part_height, left : left + part_width]
    if rng.random() < 0.5:
        part = part[:, ::-1]
    return cv2.resize(part, size, interpolation=cv2.INTER_AREA).astype(np.uint8)


def photograph(picture: Image, rng: Random) -> Image:
    """Adds uneven light, reflections, blur, noise and compression."""
    height, width = picture.shape[:2]
    light = picture.astype(np.float32)
    shade = _clouds(rng, 64, int(rng.integers(2, 5)))
    shade = cv2.resize(shade, (width, height), interpolation=cv2.INTER_CUBIC)
    light *= np.exp(shade[..., None] * rng.uniform(0, 0.25))
    light *= rng.uniform(0.82, 1.18, 3).astype(np.float32)
    light = 255 * (np.clip(light, 0, 255) / 255) ** rng.uniform(0.6, 1.6)
    light = (light - 128) * rng.uniform(0.75, 1.2) + 128 * rng.uniform(0.65, 1.2)
    if rng.random() < 0.3:
        glare = np.zeros((height, width), np.float32)
        center = (int(rng.integers(width)), int(rng.integers(height)))
        axes = rng.integers(4, max(6, max(height, width) // 6), 2)
        ellipse = (center, (int(axes[0]), int(axes[1])), rng.uniform(0, 180))
        cv2.ellipse(glare, ellipse, 1.0, -1)
        glare = cv2.GaussianBlur(glare, (0, 0), float(axes.min()) / 2 + 1)
        light += glare[..., None] * rng.uniform(40, 200)
    if rng.random() < 0.5:
        light = cv2.GaussianBlur(light, (0, 0), rng.uniform(0.3, 1.3))
    if rng.random() < 0.15:
        length = int(rng.integers(2, 6))
        kernel = np.zeros((length, length), np.float32)
        end = (int(rng.integers(length)), length - 1)
        cv2.line(kernel, (length - 1 - end[0], 0), end, 1.0)
        light = cv2.filter2D(light, -1, kernel / kernel.sum())
    light += rng.standard_normal(light.shape, np.float32) * np.float32(
        rng.uniform(0, 8)
    )
    result = np.clip(light, 0, 255).astype(np.uint8)
    quality = [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(50, 97))]
    _, data = cv2.imencode(".jpg", result, quality)
    return cv2.imdecode(data, cv2.IMREAD_COLOR).astype(np.uint8)  # pyright: ignore


def _clouds(rng: Random, side: int, detail: int) -> NDArray[np.float32]:
    coarse = rng.normal(0, 1, (detail, detail)).astype(np.float32)
    smooth = cv2.resize(coarse, (side, side), interpolation=cv2.INTER_CUBIC)
    return smooth.astype(np.float32)
