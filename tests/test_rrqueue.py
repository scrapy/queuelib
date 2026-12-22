from pathlib import Path

import pytest

from queuelib.queue import (
    FifoDiskQueue,
    FifoMemoryQueue,
    FifoSQLiteQueue,
    LifoDiskQueue,
    LifoMemoryQueue,
    LifoSQLiteQueue,
)
from queuelib.rrqueue import RoundRobinQueue

from . import DummyQueue, QueuelibTestCase, track_closed


class RRQueueTestMixin:
    def setUp(self):
        super().setUp()
        self.q = RoundRobinQueue(self.qfactory)

    def qfactory(self, key):
        raise NotImplementedError

    def test_len_nonzero(self):
        assert not self.q
        assert len(self.q) == 0
        self.q.push(b"a", "3")
        assert self.q
        self.q.push(b"b", "1")
        self.q.push(b"c", "2")
        self.q.push(b"d", "1")
        assert len(self.q) == 4
        self.q.pop()
        self.q.pop()
        self.q.pop()
        self.q.pop()
        assert not self.q
        assert len(self.q) == 0

    def test_close(self):
        self.q.push(b"a", "3")
        self.q.push(b"b", "1")
        self.q.push(b"c", "2")
        self.q.push(b"d", "1")
        iqueues = self.q.queues.values()
        assert sorted(self.q.close()) == ["1", "2", "3"]
        assert all(q.closed for q in iqueues)

    def test_clear(self):
        self.q.clear()
        assert len(self.q) == 0
        self.q.push(b"a", "3")
        self.q.push(b"b", "1")
        iqueues = list(self.q.queues.values())
        self.q.clear()
        assert len(self.q) == 0
        assert self.q.peek() is None
        assert self.q.pop() is None
        assert all(q.closed for q in iqueues)
        self.q.push(b"c", "2")
        assert self.q.pop() == b"c"
        assert not self.q.close()

    def test_close_return_active(self):
        self.q.push(b"b", "1")
        self.q.push(b"c", "2")
        self.q.push(b"a", "3")
        self.q.pop()
        assert sorted(self.q.close()) == ["2", "3"]

    def test_pop_returns_falsy_items(self):
        self.q.push(b"", "a")
        assert len(self.q) == 1
        assert self.q.peek() == b""
        assert self.q.pop() == b""
        assert len(self.q) == 0
        assert self.q.pop() is None

    def test_falsy_items_keep_round_robin_order(self):
        self.q.push(b"one", "a")
        self.q.push(b"", "b")
        self.q.push(b"two", "c")
        assert [self.q.pop(), self.q.pop(), self.q.pop()] == [b"one", b"", b"two"]


class FifoTestMixin:
    def test_push_pop_peek_key(self):
        assert self.q.peek() is None
        self.q.push(b"a", "1")
        self.q.push(b"b", "1")
        self.q.push(b"c", "2")
        self.q.push(b"d", "2")
        assert self.q.peek() == b"a"
        assert self.q.pop() == b"a"
        assert self.q.peek() == b"c"
        assert self.q.pop() == b"c"
        assert self.q.peek() == b"b"
        assert self.q.pop() == b"b"
        assert self.q.peek() == b"d"
        assert self.q.pop() == b"d"
        assert self.q.peek() is None
        assert self.q.pop() is None


class LifoTestMixin:
    def test_push_pop_peek_key(self):
        assert self.q.peek() is None
        self.q.push(b"a", "1")
        self.q.push(b"b", "1")
        self.q.push(b"c", "2")
        self.q.push(b"d", "2")
        assert self.q.peek() == b"b"
        assert self.q.pop() == b"b"
        assert self.q.peek() == b"d"
        assert self.q.pop() == b"d"
        assert self.q.peek() == b"a"
        assert self.q.pop() == b"a"
        assert self.q.peek() == b"c"
        assert self.q.pop() == b"c"
        assert self.q.peek() is None
        assert self.q.pop() is None


class TestFifoMemoryRRQueue(RRQueueTestMixin, FifoTestMixin, QueuelibTestCase):
    def qfactory(self, key):
        return track_closed(FifoMemoryQueue)()


class TestLifoMemoryRRQueue(RRQueueTestMixin, LifoTestMixin, QueuelibTestCase):
    def qfactory(self, key):
        return track_closed(LifoMemoryQueue)()


class DiskTestMixin:
    def test_peek_after_failed_push(self):
        with pytest.raises(TypeError):
            self.q.push(lambda x: x, "empty")
        self.q.push(b"next", "valid")
        assert self.q.peek() == b"next"
        assert self.q.peek() == b"next"
        assert len(self.q) == 1
        assert self.q.pop() == b"next"
        assert self.q.peek() is None
        assert not self.q.close()

    def test_nonserializable_object_one(self):
        with pytest.raises(TypeError):
            self.q.push(lambda x: x, "0")
        assert self.q.close() == []

    def test_nonserializable_object_many_close(self):
        self.q.push(b"a", "3")
        self.q.push(b"b", "1")
        with pytest.raises(TypeError):
            self.q.push(lambda x: x, "0")
        self.q.push(b"c", "2")
        assert self.q.pop() == b"a"
        assert sorted(self.q.close()) == ["1", "2"]

    def test_nonserializable_object_many_pop(self):
        self.q.push(b"a", "3")
        self.q.push(b"b", "1")
        with pytest.raises(TypeError):
            self.q.push(lambda x: x, "0")
        self.q.push(b"c", "2")
        assert self.q.pop() == b"a"
        assert self.q.pop() == b"b"
        assert self.q.pop() == b"c"
        assert self.q.pop() is None
        assert self.q.close() == []


class TestFifoDiskRRQueue(
    RRQueueTestMixin, FifoTestMixin, DiskTestMixin, QueuelibTestCase
):
    def qfactory(self, key):
        path = Path(self.qdir, str(key))
        return track_closed(FifoDiskQueue)(path)


class TestLifoDiskRRQueue(
    RRQueueTestMixin, LifoTestMixin, DiskTestMixin, QueuelibTestCase
):
    def qfactory(self, key):
        path = Path(self.qdir, str(key))
        return track_closed(LifoDiskQueue)(path)


class TestFifoSQLiteRRQueue(
    RRQueueTestMixin, FifoTestMixin, DiskTestMixin, QueuelibTestCase
):
    def qfactory(self, key):
        path = Path(self.qdir, str(key))
        return track_closed(FifoSQLiteQueue)(path)


class TestLifoSQLiteRRQueue(
    RRQueueTestMixin, LifoTestMixin, DiskTestMixin, QueuelibTestCase
):
    def qfactory(self, key):
        path = Path(self.qdir, str(key))
        return track_closed(LifoSQLiteQueue)(path)


class RRQueueStartDomainsTestMixin:
    def setUp(self):
        super().setUp()
        self.q = RoundRobinQueue(self.qfactory, start_domains=["1", "2"])

    def qfactory(self, key):
        raise NotImplementedError

    def test_peek_skips_empty_start_domain(self):
        self.q.push(b"next", "1")
        assert self.q.peek() == b"next"
        assert self.q.peek() == b"next"
        assert len(self.q) == 1
        assert self.q.pop() == b"next"
        assert not self.q.close()

    def test_push_pop_peek_key(self):
        self.q.push(b"c", "1")
        self.q.push(b"d", "2")
        assert self.q.peek() == b"d"
        assert self.q.pop() == b"d"
        assert self.q.peek() == b"c"
        assert self.q.pop() == b"c"
        assert self.q.peek() is None
        assert self.q.pop() is None

    def test_push_pop_peek_key_reversed(self):
        self.q.push(b"d", "2")
        self.q.push(b"c", "1")
        assert self.q.peek() == b"d"
        assert self.q.pop() == b"d"
        assert self.q.peek() == b"c"
        assert self.q.pop() == b"c"
        assert self.q.peek() is None
        assert self.q.pop() is None


class TestFifoMemoryRRQueueStartDomains(RRQueueStartDomainsTestMixin, QueuelibTestCase):
    def qfactory(self, key):
        return track_closed(FifoMemoryQueue)()


class TestLifoMemoryRRQueueStartDomains(RRQueueStartDomainsTestMixin, QueuelibTestCase):
    def qfactory(self, key):
        return track_closed(LifoMemoryQueue)()


class TestFifoDiskRRQueueStartDomains(RRQueueStartDomainsTestMixin, QueuelibTestCase):
    def qfactory(self, key):
        path = Path(self.qdir, str(key))
        return track_closed(FifoDiskQueue)(path)


class TestLifoDiskRRQueueStartDomains(RRQueueStartDomainsTestMixin, QueuelibTestCase):
    def qfactory(self, key):
        path = Path(self.qdir, str(key))
        return track_closed(LifoDiskQueue)(path)


class TestFifoSQLiteRRQueueStartDomains(RRQueueStartDomainsTestMixin, QueuelibTestCase):
    def qfactory(self, key):
        path = Path(self.qdir, str(key))
        return track_closed(FifoSQLiteQueue)(path)


class TestLifoSQLiteRRQueueStartDomains(RRQueueStartDomainsTestMixin, QueuelibTestCase):
    def qfactory(self, key):
        path = Path(self.qdir, str(key))
        return track_closed(LifoSQLiteQueue)(path)


class TestDummyRRQueue:
    def test_clear(self) -> None:
        q = RoundRobinQueue(lambda key: DummyQueue())  # type: ignore[arg-type,return-value]
        q.push(b"a", "1")
        q.push(b"b", "2")
        q.clear()
        assert len(q) == 0
        assert q.pop() is None
        assert not q.close()


@pytest.mark.parametrize("domains", [[], ["a", "b", "c"]])
def test_start_domains_iterator(domains):
    queues = {}
    for domain in domains:
        queue = FifoMemoryQueue()
        queue.push(domain)
        queues[domain] = queue
    queue = RoundRobinQueue(queues.__getitem__, iter(domains))
    assert len(queue) == len(domains)
    assert [queue.pop() for _ in domains] == list(reversed(domains))
    assert queue.pop() is None
    assert not queue.close()


def test_push_does_not_scan_unrelated_keys():
    comparisons = 0

    class Key(int):
        __hash__ = int.__hash__

        def __eq__(self, other):
            nonlocal comparisons
            comparisons += 1
            return super().__eq__(other)

    q = RoundRobinQueue(lambda _: FifoMemoryQueue())
    for i in range(100):
        q.push(i, Key(i))
    assert comparisons < 100
    assert [q.pop() for _ in range(100)] == list(range(100))
    assert not q.close()


def test_pop_error_keeps_queue_scheduled():
    class PopError(Exception):
        pass

    class FailsOnceQueue(FifoMemoryQueue):
        def pop(self):
            item = super().pop()
            if item == b"fail":
                raise PopError
            return item

    q = RoundRobinQueue(
        lambda key: FailsOnceQueue() if key == "faulty" else FifoMemoryQueue()
    )
    q.push(b"fail", "faulty")
    q.push(b"other-first", "other")
    q.push(b"other-second", "other")

    with pytest.raises(PopError):
        q.pop()

    q.push(b"recovered", "faulty")
    assert len(q) == 3
    assert q.peek() == b"other-first"
    assert q.pop() == b"other-first"
    assert q.pop() == b"recovered"
    assert q.pop() == b"other-second"
    assert len(q) == 0
    assert q.pop() is None
    assert not q.close()
