"""Layer (4) WBGT with the dummy source (no ESP32 station yet), plus the fused risk index.

    uv run python mvp/run_wbgt_dummy.py                         # 2 h, every 10 min
    uv run python mvp/run_wbgt_dummy.py --source none           # default config -> N/A

The risk column fuses the dummy WBGT with fixed example scores of the other three layers
(workload 60, work time 25, skin temp 50) to show WeightedSumStrict; all of it is DUMMY.
Runs on a simulated clock (instant).
"""

import argparse

from heatguard_core import FakeClock, LayerName, LayerScore, ScoreStatus
from heatguard_risk.fusion import build_fusion
from heatguard_risk.layers.wbgt import DummyWbgtConfig, WbgtConfig, WbgtLayer

EXAMPLE = {LayerName.WORKLOAD: 60.0, LayerName.WORK_TIME: 25.0, LayerName.SKIN_TEMP: 50.0}


def main() -> int:
    parser = argparse.ArgumentParser(description="Dummy WBGT layer demo.")
    parser.add_argument("--source", choices=["dummy", "none"], default="dummy")
    parser.add_argument("--minutes", type=float, default=120.0)
    parser.add_argument("--step-s", type=float, default=600.0)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    clock = FakeClock()
    layer = WbgtLayer(
        WbgtConfig(source=args.source, dummy=DummyWbgtConfig(seed=args.seed)), clock=clock
    )
    fusion = build_fusion()
    worker = "W-001"
    print(f"wbgt policy:   {layer.policy.policy_id}")
    print(f"fusion policy: {fusion.policy_id}")
    print(f"{'time':>6}  {'WBGT':>6}  {'score':>5}  {'status':<11}  {'risk':>4}  risk status")
    t = 0.0
    while t <= args.minutes * 60:
        clock.set(t)
        layer.update(t)
        site, s = layer.site(t), layer.score(worker, t)
        observed_at = clock.to_utc(t)
        scores = {
            name: LayerScore(worker, name, v, ScoreStatus.DUMMY, "example", observed_at)
            for name, v in EXAMPLE.items()
        }
        scores[LayerName.WBGT] = s
        risk = fusion.combine(worker, scores, observed_at)
        wbgt = "  -   " if site.wbgt_c is None else f"{site.wbgt_c:6.2f}"
        score = "N/A" if s.score is None else f"{s.score:.0f}"
        risk_value = "N/A" if risk.score is None else f"{risk.score:.0f}"
        missing = (
            f" missing {[m.value for m in risk.missing_layers]}" if risk.missing_layers else ""
        )
        print(
            f"{t / 60:5.0f}m  {wbgt}  {score:>5}  {s.status.value:<11}  {risk_value:>4}  "
            f"{risk.status.value}{missing}"
        )
        t += args.step_s
    print(f"health: {layer.health(t - args.step_s)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
