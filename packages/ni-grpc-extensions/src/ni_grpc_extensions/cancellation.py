"""gRPC client call cancellation."""

# Suppress mypy errors related to interceptor base classes.
# https://github.com/grpc/grpc/issues/40550
# https://github.com/python/typeshed/issues/14641
# mypy: allow-any-generics

from __future__ import annotations

import sys
import threading
import weakref
from collections.abc import Iterator
from types import TracebackType
from typing import TYPE_CHECKING, Any, Callable, TypeVar

import grpc

if TYPE_CHECKING:
    if sys.version_info >= (3, 11):
        from typing import Self
    else:
        from typing_extensions import Self

_TRequest = TypeVar("_TRequest")
_TCall = TypeVar("_TCall", bound=grpc.RpcContext)


class GrpcCancellationInterceptor(
    grpc.UnaryUnaryClientInterceptor,
    grpc.UnaryStreamClientInterceptor,
    grpc.StreamUnaryClientInterceptor,
    grpc.StreamStreamClientInterceptor,
):
    """Intercepts gRPC client calls so that they can be canceled together.

    Use :func:`enable_cancellation` to apply this interceptor to a channel. Using
    :func:`grpc.intercept_channel` directly does not support canceling blocking calls that return a
    single response, because gRPC does not give interceptors access to these calls until they are
    complete.
    """

    def __init__(self) -> None:
        """Initialize the interceptor."""
        self._lock = threading.Lock()
        self._canceled = False
        # gRPC cancels an abandoned call when it is garbage collected, so do not keep calls alive.
        self._calls: weakref.WeakSet[grpc.RpcContext] = weakref.WeakSet()

    def cancel(self) -> None:
        """Cancel ongoing calls and prevent new calls from starting.

        Canceled calls raise a :class:`grpc.RpcError` with status code
        :attr:`grpc.StatusCode.CANCELLED`. As with any gRPC future, calling ``result()`` on a
        canceled future raises :class:`grpc.FutureCancelledError` instead.
        """
        with self._lock:
            self._canceled = True
            calls = list(self._calls)
            self._calls.clear()

        for call in calls:
            call.cancel()

    def intercept_unary_unary(
        self,
        continuation: Callable[
            [grpc.ClientCallDetails, grpc._TRequest], grpc._CallFuture[grpc._TResponse]
        ],
        client_call_details: grpc.ClientCallDetails,
        request: grpc._TRequest,
    ) -> grpc._CallFuture[grpc._TResponse]:
        """Intercept a unary call."""
        return self._start_call(continuation, client_call_details, request)

    def intercept_unary_stream(
        self,
        continuation: Callable[
            [grpc.ClientCallDetails, grpc._TRequest], grpc._CallIterator[grpc._TResponse]
        ],
        client_call_details: grpc.ClientCallDetails,
        request: grpc._TRequest,
    ) -> grpc._CallIterator[grpc._TResponse]:
        """Intercept a server-streaming call."""
        return self._start_call(continuation, client_call_details, request)

    def intercept_stream_unary(
        self,
        continuation: Callable[
            [grpc.ClientCallDetails, Iterator[grpc._TRequest]], grpc._CallFuture[grpc._TResponse]
        ],
        client_call_details: grpc.ClientCallDetails,
        request_iterator: Iterator[grpc._TRequest],
    ) -> grpc._CallFuture[grpc._TResponse]:
        """Intercept a client-streaming call."""
        return self._start_call(continuation, client_call_details, request_iterator)

    def intercept_stream_stream(
        self,
        continuation: Callable[
            [grpc.ClientCallDetails, Iterator[grpc._TRequest]], grpc._CallIterator[grpc._TResponse]
        ],
        client_call_details: grpc.ClientCallDetails,
        request_iterator: Iterator[grpc._TRequest],
    ) -> grpc._CallIterator[grpc._TResponse]:
        """Intercept a bidirectional streaming call."""
        return self._start_call(continuation, client_call_details, request_iterator)

    def _start_call(
        self,
        continuation: Callable[[grpc.ClientCallDetails, _TRequest], _TCall],
        client_call_details: grpc.ClientCallDetails,
        request: _TRequest,
    ) -> _TCall:
        with self._lock:
            if self._canceled:
                raise _CanceledRpcError()

        call = continuation(client_call_details, request)

        # cancel() may have run while the call was starting, in which case it missed this call.
        with self._lock:
            canceled = self._canceled
            if not canceled:
                self._calls.add(call)
        if canceled:
            call.cancel()
        return call


def enable_cancellation(
    channel: grpc.Channel, interceptor: GrpcCancellationInterceptor
) -> grpc.Channel:
    """Return a channel whose calls are canceled by the specified interceptor.

    Args:
        channel: The channel to intercept. Calls that are made directly on this channel, or on other
            channels returned by this function, are not affected.
        interceptor: The interceptor to use for canceling calls.
    """
    return _CancelableChannel(grpc.intercept_channel(channel, interceptor))


class _CanceledRpcError(grpc.RpcError, grpc.Call):
    """Error for a call that was canceled by the client.

    This implements :class:`grpc.Call` because applications expect to get the status from any
    :class:`grpc.RpcError` that is raised by a stub.
    """

    def __init__(self) -> None:
        super().__init__("The gRPC call was canceled by the client.")

    def code(self) -> grpc.StatusCode:
        return grpc.StatusCode.CANCELLED

    def details(self) -> str:
        return str(self)

    def initial_metadata(self) -> Any:
        return ()

    def trailing_metadata(self) -> Any:
        return ()

    def is_active(self) -> bool:
        return False

    def time_remaining(self) -> Any:
        return None

    def cancel(self) -> bool:
        return False

    def add_callback(self, callback: Callable[[], None]) -> bool:
        return False


class _CancelableChannel(grpc.Channel):
    """Channel that makes blocking calls using futures, so that interceptors can cancel them."""

    def __init__(self, channel: grpc.Channel) -> None:
        self._channel = channel

    def subscribe(self, *args: Any, **kwargs: Any) -> None:
        self._channel.subscribe(*args, **kwargs)

    def unsubscribe(self, *args: Any, **kwargs: Any) -> None:
        self._channel.unsubscribe(*args, **kwargs)

    def unary_unary(self, *args: Any, **kwargs: Any) -> Any:
        return _CancelableUnaryUnaryMultiCallable(self._channel.unary_unary(*args, **kwargs))

    def unary_stream(self, *args: Any, **kwargs: Any) -> Any:
        return self._channel.unary_stream(*args, **kwargs)

    def stream_unary(self, *args: Any, **kwargs: Any) -> Any:
        return _CancelableStreamUnaryMultiCallable(self._channel.stream_unary(*args, **kwargs))

    def stream_stream(self, *args: Any, **kwargs: Any) -> Any:
        return self._channel.stream_stream(*args, **kwargs)

    def close(self) -> None:
        self._channel.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


class _CancelableUnaryUnaryMultiCallable(grpc.UnaryUnaryMultiCallable):
    def __init__(self, multi_callable: grpc.UnaryUnaryMultiCallable) -> None:
        self._multi_callable = multi_callable

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return _wait_for_response(self.future(*args, **kwargs))

    def with_call(self, *args: Any, **kwargs: Any) -> Any:
        call = self.future(*args, **kwargs)
        return _wait_for_response(call), call

    def future(self, *args: Any, **kwargs: Any) -> Any:
        return self._multi_callable.future(*args, **kwargs)


class _CancelableStreamUnaryMultiCallable(grpc.StreamUnaryMultiCallable):
    def __init__(self, multi_callable: grpc.StreamUnaryMultiCallable) -> None:
        self._multi_callable = multi_callable

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return _wait_for_response(self.future(*args, **kwargs))

    def with_call(self, *args: Any, **kwargs: Any) -> Any:
        call = self.future(*args, **kwargs)
        return _wait_for_response(call), call

    def future(self, *args: Any, **kwargs: Any) -> Any:
        return self._multi_callable.future(*args, **kwargs)


def _wait_for_response(call: Any) -> Any:
    try:
        return call.result()
    except grpc.FutureCancelledError as e:
        # FutureCancelledError is not an RpcError, so blocking callers do not expect it.
        raise _CanceledRpcError() from e
    except BaseException:
        # Do not leave the call running if waiting was interrupted, e.g. by KeyboardInterrupt.
        call.cancel()
        raise
