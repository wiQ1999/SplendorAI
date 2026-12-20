"""A virtual camera above a table. Lengths are in millimetres, `z` points up."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from splendor_photos.images import Points

type Vectors = NDArray[np.float64]


@dataclass(frozen=True)
class Camera:
    position: Vectors
    matrix: Vectors
    """Maps points in space to the picture, up to a scale."""
    focal: float

    def project(self, points: Vectors) -> Points:
        ones = np.ones((len(points), 1))
        x, y, depth = self.matrix @ np.hstack([points, ones]).T
        return np.stack([x / depth, y / depth], axis=1).astype(np.float32)

    def window(self, left: int, top: int) -> "Camera":
        """The same view, cut out from the given place of the picture."""
        shift = np.array([[1.0, 0, -left], [0, 1, -top], [0, 0, 1]])
        return Camera(self.position, shift @ self.matrix, self.focal)

    def scale_at(self, point: Vectors) -> float:
        """Pixels per millimetre for a surface that faces the camera."""
        depth = self.matrix[2] @ np.append(point, 1.0)
        return float(self.focal / depth)


def aim(
    target: Vectors,
    elevation: float,
    azimuth: float,
    distance: float,
    roll: float,
    focal: float,
    size: tuple[int, int],
) -> Camera:
    """Angles are in radians. An elevation of 90 degrees looks straight down."""
    level, lift = np.cos(elevation), np.sin(elevation)
    away = np.array([np.sin(azimuth) * level, -np.cos(azimuth) * level, lift])
    position = target + distance * away
    right = np.array([np.cos(azimuth), np.sin(azimuth), 0.0])
    down = np.cross(-away, right)
    turned = np.cos(roll) * right + np.sin(roll) * down
    rotation = np.stack([turned, np.cross(-away, turned), -away])
    width, height = size
    lens = np.array([[focal, 0, width / 2], [0, focal, height / 2], [0, 0, 1.0]])
    matrix = lens @ np.hstack([rotation, -rotation @ position[:, None]])
    return Camera(position, matrix, focal)
