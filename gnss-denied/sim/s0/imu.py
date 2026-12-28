"""Gyro and accelerometer for the simulator, from the exact path of a flight (realism.WeatherLoop), as a chip reports them: turning and change of speed over each sample, in body axes.

Sensor: Bosch BMI088, data sheet BST-BMI088-DS001 revision 1.9 (January 2024), https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmi088-ds001.pdf, and its product flyer BST-BMI088-FL000.
READ AS SEARCH EXCERPTS ONLY: this machine's network does not reach the documents. To be checked against the document before anything is quoted from here.
  from the excerpts   accelerometer noise 160 (x, y) and 190 (z) ug/sqrt(Hz), offset 20 mg, 0.2 mg/K; gyro noise 0.014 deg/s/sqrt(Hz), offset 1 deg/s, 0.015 deg/s/K, 0.1 deg/s per g
  ASSUMED, no source  offsets are measured on the ground before take-off, what is left: accelerometer 3 mg per axis (15 K of warming), gyro what the odometry of today's version turns by (the flight's own draw turn_deg_min, so both versions carry the same fault);
                      the wander in flight; the noise of motors and propellers in the accelerometer, ten times the chip's"""
import math

import numpy as np

import realism
from trajectory import G

HZ, UG, DEG = 100, 1e-6 * 9.80665, math.pi / 180                                 # HZ: the simulator's own step for gusts (realism.DT)
ACC_NOISE, ACC_SHAKE, ACC_LEFT, ACC_WANDER = np.array([160, 160, 190]) * UG, 10.0, 3e3 * UG, 100 * UG      # m/s2/sqrt(Hz); factor; m/s2; m/s2 per sqrt(s)
GYRO_NOISE, GYRO_PER_G, GYRO_WANDER = 0.014 * DEG, 0.1 * DEG / 9.80665, 2e-4 * DEG                          # rad/s/sqrt(Hz); rad/s per m/s2; rad/s per sqrt(s)


def perfect(loop, seconds, hz=HZ):
    """Times (N + 1), positions, speeds, attitudes there; turning (N x 3, rad) and change of speed without gravity (N x 3, m/s, body axes at the start of the sample) in between."""
    t = np.arange(int(round(seconds * hz)) + 1) / hz; S = [loop._state(x) for x in t]; P, V, R = (np.array([s[i] for s in S]) for i in range(3)); turn = np.array([realism._rotvec(a.T @ b) for a, b in zip(R[:-1], R[1:])])
    push = np.einsum("nji,nj->ni", R[:-1], np.diff(V, axis=0) + [0, 0, G / hz]); return t, P, V, R, turn, push


def measured(turn, push, turn_deg_min, rng, hz=HZ):
    """The same with the chip's errors. turn_deg_min: the flight's draw, the gyro's offset about the vertical axis; about the other two the same size, sign at random."""
    n, dt = len(turn), 1 / hz; off = np.array([*(rng.choice([-1, 1], 2) * abs(turn_deg_min)), turn_deg_min]) * DEG / 60; acc = rng.normal(0, ACC_LEFT, 3); walk = lambda s: np.cumsum(rng.normal(0, s * math.sqrt(dt), (n, 3)), axis=0)
    level = push / dt - [0, 0, G]                                                # the part of 1 g is measured on the ground with the offset
    return turn + dt * (off + walk(GYRO_WANDER) + GYRO_PER_G * level) + rng.normal(0, GYRO_NOISE * math.sqrt(dt), (n, 3)), push + dt * (acc + walk(ACC_WANDER)) + rng.normal(0, 1, (n, 3)) * ACC_NOISE * ACC_SHAKE * math.sqrt(dt)
