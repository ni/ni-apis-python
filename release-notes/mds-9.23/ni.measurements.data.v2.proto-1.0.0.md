<!--
Draft GitHub release body for ni/ni-apis-python.
Tag: ni.measurements.data.v2.proto/1.0.0  Title: ni.measurements.data.v2.proto 1.0.0
Created by draft_release.yml; replace its generated "# Changes" body with this text.
Reviewer: Priya. Remove this comment before saving the draft.
-->

# ni.measurements.data.v2.proto 1.0.0

The first stable release of `ni.measurements.data.v2.proto`. The package
contains the generated Python message types and gRPC service stubs for the NI
Data Store V2 API (`ni.measurements.data.v2`), used by Measurement Data Services
(MDS) 9.23 and later.

Most applications should use the high-level
[`ni.datastore`](https://pypi.org/project/ni.datastore/) 3.0.0 package or the
[`ni.measurements.data.v2.client`](https://pypi.org/project/ni.measurements.data.v2.client/)
1.0.0 gRPC client instead of these generated types directly.

## What's included

- Message types in `ni.measurements.data.v2.data_store_pb2` and
  `ni.measurements.data.v2.data_store_service_pb2` (#404).
- The `DataStoreService` gRPC stubs in
  `ni.measurements.data.v2.data_store_service_pb2_grpc` (#404). Install the
  `grpc` extra to use them: `pip install "ni.measurements.data.v2.proto[grpc]"`.
- Generated from the same
  [`ni-apis`](https://github.com/ni/ni-apis/tree/main/ni/measurements/data/v2)
  revision that MDS 9.23 is built from (#477).

## Compatibility

- Requires MDS 9.23 or later. MDS 9.22 and earlier don't serve the V2 API.
- Supports CPython 3.11 through 3.15 on Windows and Linux.
- Depends on `protobuf>=5.27.2`, `ni.datamonikers.v1.proto>=1.0.0`,
  `ni.measurements.metadata.v1.proto>=1.0.0`, and `ni.protobuf.types>=1.3.0`.
  The `grpc` extra adds `grpcio>=1.67.0,<2.0`.
- Replaces `ni.measurements.data.v1.proto`, which works only with MDS 9.22 or
  earlier. The V1 and V2 packages use separate module names, so they can be
  installed side by side.

## Documentation

- [API reference](https://nimeasurementsdatav2proto.readthedocs.io/en/latest/)
- [V2 proto definitions](https://github.com/ni/ni-apis/tree/main/ni/measurements/data/v2)
