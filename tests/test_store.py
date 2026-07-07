import time

import pytest

from hookcatch.store import BinStore, CapturedRequest


def _req(method: str = "POST", path: str = "/webhook") -> CapturedRequest:
    return CapturedRequest(
        method=method,
        path=path,
        query={},
        headers={},
        body="{}",
        client="127.0.0.1",
        timestamp=time.time(),
    )


def test_add_and_retrieve() -> None:
    store = BinStore(max_requests=10)
    store.add(_req())
    store.add(_req(method="GET"))
    assert len(store) == 2
    items = store.all()
    assert items[0].method == "POST"
    assert items[1].method == "GET"


def test_cap_evicts_oldest() -> None:
    store = BinStore(max_requests=3)
    for i in range(5):
        store.add(_req(path=f"/{i}"))
    assert len(store) == 3
    assert [req.path for req in store.all()] == ["/2", "/3", "/4"]


def test_latest_returns_n_oldest_first() -> None:
    store = BinStore(max_requests=100)
    for i in range(5):
        store.add(_req(path=f"/{i}"))
    latest = store.latest(2)
    assert [req.path for req in latest] == ["/3", "/4"]


def test_latest_zero_returns_empty() -> None:
    store = BinStore()
    store.add(_req())
    assert store.latest(0) == []


def test_clear_returns_removed_count() -> None:
    store = BinStore()
    store.add(_req())
    store.add(_req())
    removed = store.clear()
    assert removed == 2
    assert len(store) == 0


def test_invalid_max_raises() -> None:
    with pytest.raises(ValueError):
        BinStore(max_requests=0)
    with pytest.raises(ValueError):
        BinStore(max_requests=-3)


def test_to_dict_roundtrip_keys() -> None:
    payload = _req().to_dict()
    assert set(payload) == {
        "method",
        "path",
        "query",
        "headers",
        "body",
        "client",
        "timestamp",
    }


def test_thread_safety_smoke() -> None:
    # If locking is broken, a large concurrent write burst raises under
    # a thread-checking allocator or corrupts the list.
    import threading

    store = BinStore(max_requests=1000)

    def worker() -> None:
        for _ in range(200):
            store.add(_req())

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(store) == 1000  # capped exactly
