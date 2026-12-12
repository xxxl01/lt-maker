"""Optional, per-submission wall-clock diagnostics for LT_FRAME_STATS."""
from __future__ import annotations

import logging
from time import perf_counter_ns

LONG_FRAME_NS = 33_333_333
# The main thread sets this only while processing game states.
active: FrameTrace | None = None


class FrameTrace:
    def __init__(self, entry_ns, state):
        self.entry_ns = entry_ns
        self.start_state = state
        self.draw_ns = 0
        self.fetch_ns = 0
        self.execute_ns = 0
        self.peak_ns = 0
        self.peak_command = None

    def record_command(self, start_ns, event, command, *, fetching):
        elapsed = perf_counter_ns() - start_ns
        if fetching:
            self.fetch_ns += elapsed
        else:
            self.execute_ns += elapsed
        if elapsed > self.peak_ns:
            self.peak_ns = elapsed
            phase = 'fetch' if fetching else 'execute'
            self.peak_command = (event.nid, command.nid if command else '<end>', phase)

    def report(self, number, previous, state, start, input_done, state_done, updated, ready, submit, end):
        # The top-level stages partition exactly the same present-to-present
        # interval as frame_max. Script and draw times are nested in state_ms.
        previous = previous if previous is not None else self.entry_ns
        if end - previous < LONG_FRAME_NS:
            return
        event = getattr(state, 'event', None)
        msg = ("LTLONG frame=%d interval_ms=%.2f state=%s->%s event=%r "
               "gap_ms=%.2f work_wait_ms=%.2f input_ms=%.2f state_ms=%.2f "
               "audio_ms=%.2f prepare_ms=%.2f submit_wait_ms=%.2f present_ms=%.2f "
               "draw_ms=%.2f script_fetch_ms=%.2f script_execute_ms=%.2f "
               "peak_command=%r peak_ms=%.2f" %
               (number, (end - previous) / 1e6, self.start_state, getattr(state, 'name', None),
                getattr(event, 'nid', None), (self.entry_ns - previous) / 1e6,
                (start - self.entry_ns) / 1e6, (input_done - start) / 1e6,
                (state_done - input_done) / 1e6, (updated - state_done) / 1e6,
                (ready - updated) / 1e6, (submit - ready) / 1e6, (end - submit) / 1e6,
                self.draw_ns / 1e6, self.fetch_ns / 1e6, self.execute_ns / 1e6,
                self.peak_command, self.peak_ns / 1e6))
        print(msg, flush=True)
        # The editor also keeps a debug file after its console closes.
        logging.info(msg)
