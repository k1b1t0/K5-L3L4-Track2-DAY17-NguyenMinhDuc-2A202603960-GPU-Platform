"""Section 2 · autoscaling policies.  YOU EDIT THIS FILE (policy_queue).

A policy is called every DECIDE_EVERY seconds with an observation and a dict it may use
as memory. It returns the number of workers it wants (the controller clamps to [MIN, MAX]).

    Obs fields:
      t            seconds since start
      waiting      tasks in the queue, not started
      running      tasks being served right now
      ready        workers that finished cold start and take work
      starting     workers still in cold start (they cost money, serve nothing)
      cpu          mean CPU utilisation of ready workers, 0..1
      cold_s       cold start of one worker, seconds (from your Section 1 result)
      capacity     tasks/s one ready worker can serve
"""
from __future__ import annotations

import math
from dataclasses import dataclass

MIN_WORKERS, MAX_WORKERS = 1, 16
DECIDE_EVERY = 5


@dataclass
class Obs:
    t: float
    waiting: int
    running: int
    ready: int
    starting: int
    cpu: float
    cold_s: float
    capacity: float


def policy_cpu(obs: Obs, mem: dict) -> int:
    """Baseline, shaped like the Kubernetes HPA: desired = ceil(current * metric / target),
    tolerance 10 %, scale-down only after the recommendation has stayed lower for 30 s."""
    target, tol, window = 0.60, 0.10, 30
    current = obs.ready + obs.starting
    ratio = obs.cpu / target
    desired = current if abs(ratio - 1) <= tol else math.ceil(current * ratio)
    hist = mem.setdefault("recs", [])
    hist.append((obs.t, desired))
    mem["recs"] = hist = [(t, d) for t, d in hist if obs.t - t <= window]
    if desired < current:
        desired = max(d for _, d in hist)
    return desired


def policy_queue(obs: Obs, mem: dict) -> int:
    """Scale on queue backlog and estimated arrival rate, accounting for cold start and hysteresis."""
    cap = max(obs.capacity, 1e-6)
    total = obs.ready + obs.starting

    # Estimate incoming arrival rate from queue change + ready service rate
    prev = mem.get("prev")
    arr_ema = mem.get("arr_ema", 0.0)
    if prev is not None:
        dt = max(obs.t - prev["t"], 1e-6)
        served_est = min(prev["ready"] * cap * dt, prev["waiting"] + prev["running"])
        arr_inst = max(0.0, (obs.waiting - prev["waiting"] + served_est) / dt)
        arr_ema = 0.5 * arr_inst + 0.5 * arr_ema
    mem["prev"] = {"t": obs.t, "waiting": obs.waiting, "running": obs.running, "ready": obs.ready}
    mem["arr_ema"] = arr_ema

    # Target draining backlog within 1 decision interval (5s) while keeping up with arrivals
    drain_horizon = float(DECIDE_EVERY)
    needed_rate = (obs.waiting / drain_horizon) + arr_ema
    desired = max(MIN_WORKERS, min(MAX_WORKERS, math.ceil(needed_rate / cap)))

    # Avoid scaling up for tiny backlogs that current ready workers can clear within SLO (2s)
    if obs.waiting <= obs.ready * cap * 2.0 and desired > total:
        desired = total

    # Stabilization window on scale-down so we don't thrash and pay cold start again
    cooldown = max(30.0, obs.cold_s)
    hist = mem.setdefault("recs", [])
    hist.append((obs.t, desired))
    mem["recs"] = hist = [(t, d) for t, d in hist if obs.t - t <= cooldown]
    if desired < total:
        desired = min(total, max(d for _, d in hist))

    return max(MIN_WORKERS, min(MAX_WORKERS, desired))


POLICIES = {"cpu": policy_cpu, "queue": policy_queue}
