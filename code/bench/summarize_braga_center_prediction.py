"""Estimate first proposal-state disagreement on paired signing prefixes."""
from itertools import zip_longest
from pathlib import Path
import sys

SCALE = 1 << 64


def traces(path):
    with path.open() as stream:
        key = None
        for line in stream:
            kind, *values = line.rstrip().split(",")
            if kind == "T":
                if key is not None:
                    yield key, proposals
                key = tuple(map(int, values))
                proposals = []
            else:
                assert kind == "P" and key is not None
                proposals.append(tuple(map(int, values)))
        if key is not None:
            yield key, proposals


def state_difference_probability(a, b):
    if a == b:
        return 0
    # A comparator's decision and byte count are constant on each interval
    # defined by the endpoints of the cutoff's successive byte prefixes.
    endpoints = {0, SCALE}
    for cutoff in (a, b):
        for shift in range(0, 64, 8):
            lo = (cutoff >> shift) << shift
            endpoints.update((lo, lo + (1 << shift)))
    def state(word, cutoff):
        differing_bits = (word ^ cutoff).bit_length()
        consumed = 8 if differing_bits == 0 else 8 - (differing_bits - 1) // 8
        return word < cutoff, consumed
    points = sorted(endpoints)
    return sum(hi - lo for lo, hi in zip(points, points[1:])
               if state(lo, a) != state(lo, b)) / SCALE


def main():
    directory = Path(sys.argv[1])
    center_total = cutoff_total = state_total = floor_total = 0
    samples = proposals = stopped = 0
    floor_crossings = offset_changes = coin_changes = byte_count_changes = 0
    max_floor_delta = 0
    coordinates = []
    for (key, a), (other_key, b) in zip_longest(
        traces(directory / "trace-upstream.csv"),
        traces(directory / "trace-projected.csv"),
    ):
        assert key == other_key
        samples += 1
        coordinates.append(key)
        for left, right in zip(a, b):
            base, offset, r, inverse, cutoff, accept, consumed = left
            base2, offset2, r2, _, cutoff2, accept2, consumed2 = right
            if base != base2 or offset != offset2:
                if base != base2:
                    floor_crossings += 1
                    delta = abs((base - base2) * SCALE + r - r2)
                    max_floor_delta = max(max_floor_delta, delta)
                else:
                    offset_changes += 1
                stopped += 1
                break
            # At fixed width and floor, p'(mu) = p * (z-r) * inverse_width**2.
            proposals += 1
            center_total += cutoff / SCALE * abs(offset - r / SCALE) * (inverse / SCALE)**2 * abs(r-r2) / SCALE
            if accept and accept2:
                # Each accepted proposal represents one leaf center.
                floor_total += abs(r-r2) / SCALE
            cutoff_total += abs(cutoff-cutoff2) / SCALE
            state_total += state_difference_probability(cutoff, cutoff2)
            if (accept, consumed) != (accept2, consumed2):
                if accept != accept2:
                    coin_changes += 1
                else:
                    byte_count_changes += 1
                stopped += 1
                break
        else:
            assert len(a) == len(b)
    for variant in ("upstream", "projected"):
        traced = (directory / f"trace-{variant}.bin").read_bytes()
        assert len(traced) == 667 * len(coordinates)
        with (directory / f"{variant}.bin").open("rb") as full:
            for index, (key, trial) in enumerate(coordinates):
                full.seek(667 * (10000 * key + trial - 1))
                assert traced[667*index:667*(index+1)] == full.read(667)
    print(f"Instrumented outputs and attempt flags match the full audit on all {samples} inputs.")
    if len(sys.argv) == 3:
        assert samples == len(Path(sys.argv[2]).read_text().splitlines())
        print(f"Traced expansion mismatches: {samples}.")
        print(f"First differences: floor {floor_crossings}; proposal offset {offset_changes}; "
              f"coin outcome {coin_changes}; lazy-byte count {byte_count_changes}; "
              f"none during sampler trace {samples-stopped}.")
        print(f"Largest center difference at first floor crossings: {max_floor_delta/SCALE:.9e}.")
        return
    assert samples == 100
    print(f"Requests: {samples}. Aligned proposals: {proposals}. Divergent sampled prefixes: {stopped}.")
    print(f"Per-request first-order center-only coin estimate: {center_total / samples:.9e}")
    print(f"Per-request sum of paired cutoff differences: {cutoff_total / samples:.9e}")
    print(f"Per-request sum for coin decision or lazy-byte count: {state_total / samples:.9e}")
    print(f"Per-request floor-crossing estimate under a uniform fractional-center model: {floor_total / samples:.9e}")


if __name__ == "__main__":
    main()
