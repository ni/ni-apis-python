from __future__ import annotations

import gc
import logging
import threading
from collections.abc import Callable, Generator, Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import grpc
import pytest
from pytest import LogCaptureFixture

from ni_grpc_extensions.cancellation import GrpcCancellationInterceptor, enable_cancellation
from ni_grpc_extensions.loggers import ClientLogger

_TIMEOUT = 10.0


class _Service:
    """Test service with one method for each kind of gRPC call."""

    def __init__(self) -> None:
        self.block = False
        self.call_count = 0
        self.started = threading.Semaphore(0)
        self.canceled = threading.Semaphore(0)
        self.release = threading.Event()

    def _handle(self, context: grpc.ServicerContext) -> None:
        self.call_count += 1
        context.add_callback(lambda: self._on_done())
        self.started.release()
        if self.block:
            # Do not time out, because completing the call would look like a cancellation.
            self.release.wait()

    def _on_done(self) -> None:
        if not self.release.is_set():
            self.canceled.release()

    def unary_unary(self, request: bytes, context: grpc.ServicerContext) -> bytes:
        self._handle(context)
        if request == b"error":
            context.abort(grpc.StatusCode.NOT_FOUND, "Not found")
        return request

    def unary_stream(self, request: bytes, context: grpc.ServicerContext) -> Iterator[bytes]:
        self._handle(context)
        yield request

    def stream_unary(self, requests: Iterator[bytes], context: grpc.ServicerContext) -> bytes:
        self._handle(context)
        return b"".join(requests)

    def stream_stream(
        self, requests: Iterator[bytes], context: grpc.ServicerContext
    ) -> Iterator[bytes]:
        self._handle(context)
        yield from requests


_BLOCKING_CALLS: dict[str, Callable[[Any], Any]] = {
    "unary_unary": lambda channel: channel.unary_unary("/test/unary_unary")(b"a"),
    "unary_unary_with_call": (
        lambda channel: channel.unary_unary("/test/unary_unary").with_call(b"a")[0]
    ),
    "unary_stream": lambda channel: b"".join(channel.unary_stream("/test/unary_stream")(b"a")),
    "stream_unary": lambda channel: channel.stream_unary("/test/stream_unary")(iter([b"a"])),
    "stream_unary_with_call": (
        lambda channel: channel.stream_unary("/test/stream_unary").with_call(iter([b"a"]))[0]
    ),
    "stream_stream": (
        lambda channel: b"".join(channel.stream_stream("/test/stream_stream")(iter([b"a"])))
    ),
}

all_blocking_calls = pytest.mark.parametrize(
    "make_call", _BLOCKING_CALLS.values(), ids=_BLOCKING_CALLS.keys()
)


@all_blocking_calls
def test___ongoing_call___cancel___raises_canceled_error(
    service: _Service,
    channel: grpc.Channel,
    executor: ThreadPoolExecutor,
    make_call: Callable[[grpc.Channel], Any],
) -> None:
    interceptor = GrpcCancellationInterceptor()
    service.block = True
    result = executor.submit(make_call, enable_cancellation(channel, interceptor))
    assert service.started.acquire(timeout=_TIMEOUT)

    interceptor.cancel()

    with pytest.raises(grpc.RpcError) as exc_info:
        result.result(_TIMEOUT)
    assert exc_info.value.code() == grpc.StatusCode.CANCELLED
    assert service.canceled.acquire(timeout=_TIMEOUT)


@all_blocking_calls
def test___canceled_interceptor___make_call___raises_canceled_error_without_calling_service(
    service: _Service, channel: grpc.Channel, make_call: Callable[[grpc.Channel], Any]
) -> None:
    interceptor = GrpcCancellationInterceptor()
    cancelable_channel = enable_cancellation(channel, interceptor)
    interceptor.cancel()

    with pytest.raises(grpc.RpcError) as exc_info:
        make_call(cancelable_channel)

    assert exc_info.value.code() == grpc.StatusCode.CANCELLED
    # Give a call that leaked through a chance to reach the service.
    _BLOCKING_CALLS["unary_unary"](channel)
    assert service.call_count == 1


@all_blocking_calls
def test___no_cancellation___make_call___returns_response(
    channel: grpc.Channel, make_call: Callable[[grpc.Channel], Any]
) -> None:
    interceptor = GrpcCancellationInterceptor()

    assert make_call(enable_cancellation(channel, interceptor)) == b"a"


def test___ongoing_future___cancel___future_is_canceled(
    service: _Service, channel: grpc.Channel
) -> None:
    interceptor = GrpcCancellationInterceptor()
    service.block = True
    cancelable_channel: Any = enable_cancellation(channel, interceptor)
    future = cancelable_channel.unary_unary("/test/unary_unary").future(b"a")
    assert service.started.acquire(timeout=_TIMEOUT)

    interceptor.cancel()

    assert future.cancelled()
    with pytest.raises(grpc.FutureCancelledError):
        future.result(_TIMEOUT)


def test___shared_channel___cancel___does_not_cancel_calls_from_other_interceptor(
    service: _Service, channel: grpc.Channel, executor: ThreadPoolExecutor
) -> None:
    interceptor, other_interceptor = GrpcCancellationInterceptor(), GrpcCancellationInterceptor()
    make_call = _BLOCKING_CALLS["unary_unary"]
    service.block = True
    result = executor.submit(make_call, enable_cancellation(channel, interceptor))
    other_result = executor.submit(make_call, enable_cancellation(channel, other_interceptor))
    assert service.started.acquire(timeout=_TIMEOUT)
    assert service.started.acquire(timeout=_TIMEOUT)

    interceptor.cancel()

    with pytest.raises(grpc.RpcError):
        result.result(_TIMEOUT)
    service.release.set()
    assert other_result.result(_TIMEOUT) == b"a"


def test___cancel_while_call_is_starting___call_is_canceled(
    service: _Service, channel: grpc.Channel
) -> None:
    class CancelAfterStarting(grpc.UnaryUnaryClientInterceptor):
        def intercept_unary_unary(
            self, continuation: Any, client_call_details: grpc.ClientCallDetails, request: Any
        ) -> Any:
            call = continuation(client_call_details, request)
            interceptor.cancel()
            return call

    interceptor = GrpcCancellationInterceptor()
    service.block = True
    inner_channel = grpc.intercept_channel(channel, CancelAfterStarting())

    with pytest.raises(grpc.RpcError) as exc_info:
        _BLOCKING_CALLS["unary_unary"](enable_cancellation(inner_channel, interceptor))

    assert exc_info.value.code() == grpc.StatusCode.CANCELLED


def test___service_error___make_call___raises_service_error(channel: grpc.Channel) -> None:
    cancelable_channel: Any = enable_cancellation(channel, GrpcCancellationInterceptor())

    with pytest.raises(grpc.RpcError) as exc_info:
        cancelable_channel.unary_unary("/test/unary_unary")(b"error")

    assert exc_info.value.code() == grpc.StatusCode.NOT_FOUND
    assert exc_info.value.details() == "Not found"


def test___abandoned_stream___collect_garbage___call_is_canceled(
    service: _Service, channel: grpc.Channel
) -> None:
    interceptor = GrpcCancellationInterceptor()
    service.block = True
    cancelable_channel: Any = enable_cancellation(channel, interceptor)
    stream = cancelable_channel.unary_stream("/test/unary_stream")(b"a")
    assert service.started.acquire(timeout=_TIMEOUT)

    del stream
    gc.collect()

    assert service.canceled.acquire(timeout=_TIMEOUT)


@all_blocking_calls
def test___client_logging_enabled___cancel___logs_call_complete(
    service: _Service,
    channel: grpc.Channel,
    executor: ThreadPoolExecutor,
    make_call: Callable[[grpc.Channel], Any],
    caplog: LogCaptureFixture,
) -> None:
    interceptor = GrpcCancellationInterceptor()
    service.block = True
    logging_channel = grpc.intercept_channel(channel, ClientLogger())
    with caplog.at_level(logging.DEBUG):
        result = executor.submit(make_call, enable_cancellation(logging_channel, interceptor))
        assert service.started.acquire(timeout=_TIMEOUT)

        interceptor.cancel()

        with pytest.raises(grpc.RpcError) as exc_info:
            result.result(_TIMEOUT)
    assert exc_info.value.code() == grpc.StatusCode.CANCELLED
    assert any("gRPC client call complete" in r.message for r in caplog.records)


@pytest.fixture
def service() -> Generator[_Service]:
    service = _Service()
    yield service
    service.release.set()


@pytest.fixture
def channel(service: _Service) -> Generator[grpc.Channel]:
    with ThreadPoolExecutor(max_workers=4) as server_executor:
        server = grpc.server(server_executor)
        server.add_generic_rpc_handlers(
            (
                grpc.method_handlers_generic_handler(
                    "test",
                    {
                        "unary_unary": grpc.unary_unary_rpc_method_handler(service.unary_unary),
                        "unary_stream": grpc.unary_stream_rpc_method_handler(service.unary_stream),
                        "stream_unary": grpc.stream_unary_rpc_method_handler(service.stream_unary),
                        "stream_stream": grpc.stream_stream_rpc_method_handler(
                            service.stream_stream
                        ),
                    },
                ),
            )
        )
        port = server.add_insecure_port("127.0.0.1:0")
        server.start()
        try:
            with grpc.insecure_channel(f"127.0.0.1:{port}") as channel:
                yield channel
        finally:
            service.release.set()
            server.stop(0).wait()


@pytest.fixture
def executor(service: _Service) -> Generator[ThreadPoolExecutor]:
    with ThreadPoolExecutor(max_workers=2) as executor:
        yield executor
        # Unblock ongoing calls so that a failed test does not hang.
        service.release.set()
