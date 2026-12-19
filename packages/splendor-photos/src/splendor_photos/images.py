"""Prepares images for the networks, both in training and in the app."""

import cv2
import numpy as np
from numpy.typing import NDArray

type Image = NDArray[np.uint8]
"""Height, width and three colors in the order blue, green, red."""
type Points = NDArray[np.float32]
"""One row with x and y per point."""

FACE_WIDTH = 128
FACE_HEIGHT = 176
STACK_SIZE = 224
STRIDE = 32
_STACK_MARGIN = 1.2
_FACE_MARGIN = 1.14
"""Keeps the numbers at the edge in view when the corners are a little off."""
_MEAN = np.array([0.406, 0.456, 0.485], np.float32)
_DEVIATION = np.array([0.225, 0.224, 0.229], np.float32)


def normalize(images: NDArray[np.uint8]) -> NDArray[np.float32]:
    """Turns images with colors last into network input with colors first."""
    scaled = (images.astype(np.float32) / 255 - _MEAN) / _DEVIATION
    return np.moveaxis(scaled, -1, -3).astype(np.float32)


def fit(image: Image, longest: int) -> tuple[Image, float]:
    """Scales an image and pads it to a size the detector accepts."""
    height, width = image.shape[:2]
    scale = longest / max(height, width)
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    method = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    scaled = cv2.resize(image, size, interpolation=method)
    right, bottom = -size[0] % STRIDE, -size[1] % STRIDE
    padded = cv2.copyMakeBorder(scaled, 0, bottom, 0, right, cv2.BORDER_CONSTANT)
    return padded.astype(np.uint8), scale


def straighten(image: Image, corners: Points) -> Image:
    """Cuts out a card or noble given its corners, clockwise from the top left."""
    center = corners.mean(axis=0)
    wider = (corners - center) * _FACE_MARGIN + center
    return _cut(image, wider, FACE_WIDTH, FACE_HEIGHT)


def cut_stack(image: Image, corners: Points) -> Image:
    """Cuts out a square around a stack of tokens, keeping its proportions."""
    low, high = corners.min(axis=0), corners.max(axis=0)
    center = (low + high) / 2
    half = float((high - low).max()) / 2 * _STACK_MARGIN
    signs = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], np.float32)
    square = (center + signs * half).astype(np.float32)
    return _cut(image, square, STACK_SIZE, STACK_SIZE)


def _cut(image: Image, corners: Points, width: int, height: int) -> Image:
    corners = corners.astype(np.float32)
    low = np.floor(corners.min(axis=0)).astype(int) - 2
    high = np.ceil(corners.max(axis=0)).astype(int) + 3
    left, top = np.maximum(low, 0)
    right, bottom = np.minimum(high, [image.shape[1], image.shape[0]])
    if right <= left or bottom <= top:
        return np.zeros((height, width, 3), np.uint8)
    part = image[top:bottom, left:right]
    corners = corners - np.array([left, top], np.float32)
    # Shrinking first keeps small digits smooth instead of skipping pixels.
    side = max(
        cv2.norm(corners[1], corners[0]) / width,
        cv2.norm(corners[3], corners[0]) / height,
    )
    if side > 1.5:
        size = (
            max(1, round(part.shape[1] / side)),
            max(1, round(part.shape[0] / side)),
        )
        ratio = np.array(size) / np.array([part.shape[1], part.shape[0]])
        part = cv2.resize(part, size, interpolation=cv2.INTER_AREA)
        corners = (corners * ratio).astype(np.float32)
    target = np.array([[0, 0], [width, 0], [width, height], [0, height]], np.float32)
    transform = cv2.getPerspectiveTransform(corners, target)
    return cv2.warpPerspective(part, transform, (width, height)).astype(np.uint8)
