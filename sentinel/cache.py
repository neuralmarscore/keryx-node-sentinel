# Keryx Node Sentinel – Copyright (c) 2026 raran88 – GPL-3.0-only (see LICENSE)
"""Remembers the results of slow functions, so ten open windows ask the internet only once."""
import copy
import functools
import threading
import time


def cached(ttl: float = None):
    """@cached(60) keeps each result for 60 s and hands out copies, @cached() keeps the first result for ever (connections).
    Calls with the same arguments wait for each other instead of doing the work twice."""
    def wrap(fn):
        store, lock = {}, threading.Lock()      # arguments -> [lock of this call, valid until, result]

        @functools.wraps(fn)
        def call(*args, **kwargs):
            key, now = (args, tuple(sorted(kwargs.items()))), time.monotonic()
            with lock:
                for k in [k for k, e in store.items() if e[1] < now and not e[0].locked()] if len(store) > 200 else ():
                    del store[k]
                entry = store.setdefault(key, [threading.Lock(), -1.0, None])
            with entry[0]:
                if entry[1] < time.monotonic():
                    entry[2] = fn(*args, **kwargs)
                    entry[1] = float("inf") if ttl is None else time.monotonic() + ttl
                return entry[2] if ttl is None else copy.deepcopy(entry[2])

        def clear():
            with lock:
                store.clear()
        call.clear = clear
        return call
    return wrap
