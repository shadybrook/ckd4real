"""Read-only batch source. Simulated transport uses the profile sample clock."""

import asyncio
import math
from contextlib import aclosing


async def recording(samples, delay):
    size = math.ceil(len(samples) / 24)
    for offset in range(0, len(samples), size):
        await asyncio.sleep(delay)
        yield samples[offset : offset + size]


async def capture(samples, source, *, reader=None, timeout=2):
    # The simulated device must deliver every frame in order. A future physical
    # adapter needs its own clock/coverage contract before it can be selected.
    if reader is None:
        reader = recording(samples, 0.09 if source == "simulated" else 0.035)
    count = 0
    async with aclosing(reader):
        while True:
            try:
                batch = await asyncio.wait_for(anext(reader), timeout)
            except StopAsyncIteration:
                break
            except TimeoutError as exc:
                raise ValueError("Stale stream: no samples received.") from exc
            if not isinstance(batch, list) or not batch:
                raise ValueError("Empty or malformed sample batch.")
            for row in batch:
                if (
                    not isinstance(row, list)
                    or len(row) != len(samples[0])
                    or any(
                        type(v) not in (float, int) or not math.isfinite(v) for v in row
                    )
                ):
                    raise ValueError("Malformed sample.")
                if count >= len(samples) or row[0] != samples[count][0]:
                    raise ValueError("Missing, stale or out-of-order sample.")
                count += 1
            yield batch
    if count != len(samples):
        raise ValueError("Incomplete recording.")
