"""Estimate compute-only cost from measured GPU rendering time."""
import argparse
import json
import math

def estimate(duration, shot_seconds, measured_seconds, hourly_cost, retry_factor=1.0):
    values = (duration, shot_seconds, measured_seconds, hourly_cost, retry_factor)
    if not all(math.isfinite(v) for v in values):
        raise ValueError("Inputs must be finite")
    if not 5 <= duration <= 7200 or not 1 <= shot_seconds <= 12 or measured_seconds <= 0 or hourly_cost < 0 or retry_factor < 1:
        raise ValueError("Invalid benchmark or duration")
    shots = math.ceil(duration / shot_seconds)
    hours = shots * measured_seconds * retry_factor / 3600
    return {"shots": shots, "estimated_gpu_hours": hours,
            "estimated_compute_cost": hours * hourly_cost,
            "cost_per_output_second": hours * hourly_cost / duration}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--duration", type=int, required=True)
    p.add_argument("--shot-seconds", type=int, required=True)
    p.add_argument("--measured-seconds", type=float, required=True)
    p.add_argument("--hourly-cost", type=float, required=True)
    p.add_argument("--retry-factor", type=float, default=1.0)
    a = p.parse_args()
    print(json.dumps(estimate(a.duration,a.shot_seconds,a.measured_seconds,a.hourly_cost,a.retry_factor),indent=2))
