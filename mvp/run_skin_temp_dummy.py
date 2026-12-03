"""Layer (3) skin-temperature deviation with the dummy source (no thermal camera yet).

    uv run python mvp/run_skin_temp_dummy.py                    # 3 workers, 30 min, every 2 min
    uv run python mvp/run_skin_temp_dummy.py --workers 1        # no comparison group -> N/A
    uv run python mvp/run_skin_temp_dummy.py --source none      # default config -> N/A

Runs on a simulated clock (instant). Every value is DUMMY and labelled as such.
"""

import argparse

from heatguard_core import FakeClock
from heatguard_risk.layers.skin_temp import DummySkinTempConfig, SkinTempConfig, SkinTempLayer


def main() -> int:
    parser = argparse.ArgumentParser(description="Dummy skin-temperature layer demo.")
    parser.add_argument("--source", choices=["dummy", "none"], default="dummy")
    parser.add_argument("--workers", type=int, default=3, help="number of visible workers")
    parser.add_argument("--minutes", type=float, default=30.0)
    parser.add_argument("--step-s", type=float, default=120.0)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    clock = FakeClock()
    config = SkinTempConfig(source=args.source, dummy=DummySkinTempConfig(seed=args.seed))
    layer = SkinTempLayer(config, clock=clock)
    workers = [f"W-{i:03d}" for i in range(1, args.workers + 1)]
    print(f"policy: {layer.policy.policy_id}")
    print(f"{'time':>6}  " + "  ".join(f"{w:^22}" for w in workers))
    print(f"{'':>6}  " + "  ".join(f"{'temp   dev   score':^22}" for _ in workers))
    t = 0.0
    while t <= args.minutes * 60:
        clock.set(t)
        layer.update(workers, t)
        cells = []
        for w in workers:
            r, s = layer.reading(w, t), layer.score(w, t)
            temp = "  -  " if r is None else f"{r.temp_c:5.2f}"
            dev = "  -  " if r is None or r.deviation_c is None else f"{r.deviation_c:+5.2f}"
            value = "N/A" if s.score is None else f"{s.score:3.0f}"
            cells.append(f"{temp} {dev} {value:>3} {s.status.value[:5]:<5}")
        print(f"{t / 60:5.0f}m  " + "  ".join(cells))
        t += args.step_s
    last = layer.score(workers[0], t - args.step_s)
    if last.reason:
        print(f"reason: {last.reason}")
    print(f"health: {layer.health(t - args.step_s)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
