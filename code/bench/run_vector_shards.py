"""Evaluate disjoint key ranges and join their vector streams in key order."""
from contextlib import ExitStack
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


def run(binary, keys_path, output_path, key_count, cpus):
    keys = Path(keys_path).read_bytes()
    record, remainder = divmod(len(keys), key_count)
    assert record and not remainder and 0 < len(cpus) <= key_count
    assert len(set(cpus)) == len(cpus)
    output = Path(output_path)
    with TemporaryDirectory(prefix=f"{output.name}.", dir=output.parent) as tmp:
        work = Path(tmp)
        with ExitStack() as stack:
            shards = []
            for index, cpu in enumerate(cpus):
                first = key_count * index // len(cpus)
                end = key_count * (index + 1) // len(cpus)
                shard_keys = work / f"{index}.keys"
                shard_out = work / f"{index}.vectors"
                shard_keys.write_bytes(keys[first * record:end * record])
                child = stack.enter_context(subprocess.Popen(
                    ["taskset", "-c", cpu, binary, "vectors", str(first), str(end)],
                    stdin=stack.enter_context(shard_keys.open("rb")),
                    stdout=stack.enter_context(shard_out.open("wb")),
                ))
                shards.append((shard_out, child))
            statuses = [child.wait() for _, child in shards]
            if any(statuses):
                raise RuntimeError(f"{binary}: failed shards {statuses}")
        joined = work / "joined"
        with joined.open("wb") as target:
            for shard, _ in shards:
                with shard.open("rb") as source:
                    shutil.copyfileobj(source, target)
        joined.replace(output)


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5].split(","))
