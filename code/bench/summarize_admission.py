"""Compare the guarded signer with the original on identical test streams."""
import csv
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent


def read(mode):
    with (ROOT / f"admission-{mode}.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    result = {(r["key"], r["mode"]): r for r in rows}
    assert len(rows) == len(result) == 256
    return result


def main():
    baseline, guarded, rejected = map(read, ("baseline", "guarded", "reject"))
    assert baseline.keys() == guarded.keys() == rejected.keys()
    assert all(row["status"] == "-3" and row["signature_bytes"] == "0"
               for row in rejected.values())
    for mode in ("dynamic", "expanded"):
        keys = [key for key in baseline if key[1] == mode]
        accepted = [key for key in keys if guarded[key]["status"] == "0"]
        assert all(baseline[key]["status"] == "0" for key in keys)
        for key in accepted:
            for field in ("signature_bytes", "checksum"):
                assert baseline[key][field] == guarded[key][field]
        base_ticks = [int(baseline[key]["sign_tsc_ticks"]) for key in accepted]
        gate_ticks = [int(guarded[key]["sign_tsc_ticks"]) for key in accepted]
        assert min(base_ticks) > 0 and min(gate_ticks) > 0
        print(f"{mode}: {len(accepted)}/{len(keys)} admitted, "
              f"median baseline {median(base_ticks):,.0f} TSC ticks, "
              f"median guarded {median(gate_ticks):,.0f} TSC ticks, "
              f"median paired overhead {median(b - a for a, b in zip(base_ticks, gate_ticks)):,.0f} TSC ticks")
    print("All 256 forced-rejection requests returned the format error without changing the signature buffer.")


if __name__ == "__main__":
    main()
