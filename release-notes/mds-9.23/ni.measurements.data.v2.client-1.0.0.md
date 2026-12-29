<!--
Draft GitHub release body for ni/ni-apis-python.
Tag: ni.measurements.data.v2.client/1.0.0  Title: ni.measurements.data.v2.client 1.0.0
Created by draft_release.yml; replace its generated "# Changes" body with this text.
Publish only after ni.measurements.data.v2.proto 1.0.0 is on PyPI.
Reviewer: Priya. Remove this comment before saving the draft.
-->

# ni.measurements.data.v2.client 1.0.0

The first stable release of `ni.measurements.data.v2.client`, a gRPC client for
the NI Data Store V2 API in Measurement Data Services (MDS) 9.23 and later.

The client sends and returns the generated protobuf messages from
`ni.measurements.data.v2.proto`. For a Python-native API with typed objects,
`hightime` timestamps, and builders for update masks, use
[`ni.datastore`](https://pypi.org/project/ni.datastore/) 3.0.0, which is built
on this client.

## What's included

- `ni.measurements.data.v2.client.DataStoreClient`, with one method for each
  `DataStoreService` RPC (#404):
  - Create, get, query, update, and delete for test results, steps, and
    measurements, including the `batch_` variants.
  - Adding and removing step conditions and test result and measurement
    metadata.
  - Reading measurement values with `read_measurement_values`.
- Service location through the NI Discovery Service by default (#404). You
  can pass a `grpc_channel`, a shared `grpc_channel_pool`, or a
  `discovery_client` instead.
- Use as a context manager, or call `close()`, to release the channels that the
  client owns (#404).

## Compatibility

- Requires MDS 9.23 or later. MDS 9.22 and earlier don't serve the V2 API.
- Supports CPython 3.11 through 3.15 on Windows and Linux.
- Depends on `ni.measurements.data.v2.proto[grpc]>=1.0.0`,
  `grpcio>=1.67.0,<2.0`, `ni-grpc-extensions>=1.1.0`, and
  `ni.measurementlink.discovery.v1.client>=1.1.0`.
- Replaces `ni.measurements.data.v1.client`, which works only with MDS 9.22 or
  earlier. The V2 client isn't source-compatible with the V1 client: V2 uses
  the `ni.measurements.data.v2` messages and RPCs.

## Documentation

- [API reference](https://nimeasurementsdatav2client.readthedocs.io/en/latest/)
- [`ni.measurements.data.v2.proto` 1.0.0 release](https://github.com/ni/ni-apis-python/releases/tag/ni.measurements.data.v2.proto%2F1.0.0)
