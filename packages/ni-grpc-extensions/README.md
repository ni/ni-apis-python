# Table of Contents

- [Table of Contents](#table-of-contents)
- [About](#about)
  - [Operating System Support](#operating-system-support)
  - [Python Version Support](#python-version-support)
- [Canceling Client Calls](#canceling-client-calls)

# About

`ni-grpc-extensions` is a Python package that provides channel pool handling and client call
cancellation for gRPC communication.

NI created and supports this package.

## Operating System Support

``ni-grpc-extensions` supports Windows and Linux operating systems.

## Python Version Support

``ni-grpc-extensions` supports CPython 3.11+.

# Canceling Client Calls

Closing a `GrpcChannelPool` closes its channels, which cancels all ongoing calls on those channels.

To cancel only the calls from one client, including when the channel is shared with other clients,
use `GrpcCancellationInterceptor`:

```python
from ni_grpc_extensions.cancellation import GrpcCancellationInterceptor, enable_cancellation

interceptor = GrpcCancellationInterceptor()
stub = MyServiceStub(enable_cancellation(channel_pool.get_channel(target), interceptor))

# From another thread: cancel this stub's ongoing calls and prevent new ones from starting.
interceptor.cancel()
```

Canceled calls raise a `grpc.RpcError` with status code `grpc.StatusCode.CANCELLED`.
