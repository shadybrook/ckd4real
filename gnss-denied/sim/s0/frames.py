"""Frames, attitude and the pinhole camera used by every S0 module.

World: ENU metres (x east, y north, z up).
Body:  FLU (x forward, y left, z up).
Camera: OpenCV (x right, y down, z along the optical axis).

The navigation camera looks straight down the body's -z axis, with the top of
the image toward the nose. Pixel (u, v) = (column, row), integer at pixel centre.
"""

from dataclasses import dataclass
import math

import numpy as np

# Columns are the camera axes written in body coordinates:
#   camera x (image right) = body -y
#   camera y (image down)  = body -x (image top is the nose)
#   camera z (optical axis) = body -z (straight down when level)
R_BC = np.array(
    [
        [0.0, -1.0, 0.0],
        [-1.0, 0.0, 0.0],
        [0.0, 0.0, -1.0],
    ]
)
assert abs(np.linalg.det(R_BC) - 1.0) < 1e-12, "R_BC must be a proper rotation"


def rot_x(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=float)


def rot_y(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], dtype=float)


def rot_z(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=float)


def attitude_from_thrust(specific_force: np.ndarray, yaw: float) -> np.ndarray:
    """Body-to-world rotation of a quad whose thrust axis is the specific force.

    A multirotor can only push along its body z axis, so the attitude is fixed
    by the force it needs plus the heading (differential flatness).
    yaw is measured from east, counter-clockwise (ENU convention).
    """
    f = np.asarray(specific_force, dtype=float)
    z_b = f / np.linalg.norm(f)
    heading = np.array([math.cos(yaw), math.sin(yaw), 0.0])
    y_b = np.cross(z_b, heading)
    norm = np.linalg.norm(y_b)
    if norm < 1e-9:
        raise ValueError("thrust is horizontal along the heading; attitude is undefined")
    y_b /= norm
    x_b = np.cross(y_b, z_b)
    return np.column_stack([x_b, y_b, z_b])


def tilt_deg(r_wb: np.ndarray) -> float:
    """Angle between the body z axis and world up."""
    return math.degrees(math.acos(max(-1.0, min(1.0, float(r_wb[2, 2])))))


def perturb_attitude(r_wb: np.ndarray, roll_pitch_sigma_deg: float, yaw_sigma_deg: float,
                     rng: np.random.Generator) -> np.ndarray:
    """An attitude estimate: heading error about world up, tilt error about body x/y."""
    d_yaw = math.radians(rng.normal(0.0, yaw_sigma_deg))
    d_roll = math.radians(rng.normal(0.0, roll_pitch_sigma_deg))
    d_pitch = math.radians(rng.normal(0.0, roll_pitch_sigma_deg))
    return rot_z(d_yaw) @ r_wb @ rot_x(d_roll) @ rot_y(d_pitch)


@dataclass(frozen=True)
class Camera:
    """Ideal global-shutter pinhole camera (no lens distortion in S0)."""

    width: int = 640
    height: int = 480
    hfov_deg: float = 70.0

    @property
    def fx(self) -> float:
        return (self.width / 2.0) / math.tan(math.radians(self.hfov_deg) / 2.0)

    @property
    def fy(self) -> float:
        return self.fx

    @property
    def cx(self) -> float:
        return (self.width - 1) / 2.0

    @property
    def cy(self) -> float:
        return (self.height - 1) / 2.0

    def rays_world(self, r_wb: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
        """Unnormalised world-frame ray directions for pixels (u, v); shape (..., 3)."""
        d_c = np.stack(
            [(u - self.cx) / self.fx, (v - self.cy) / self.fy, np.ones_like(u)], axis=-1
        )
        r_wc = r_wb @ R_BC
        return d_c @ r_wc.T

    def project(self, c_w: np.ndarray, r_wb: np.ndarray, p_w: np.ndarray):
        """Project world points (..., 3). Returns u, v and depth along the optical axis."""
        r_cw = (r_wb @ R_BC).T
        p_c = (p_w - c_w) @ r_cw.T
        z = p_c[..., 2]
        u = self.fx * p_c[..., 0] / z + self.cx
        v = self.fy * p_c[..., 1] / z + self.cy
        return u, v, z
