<!--
Draft GitHub release body for ni/ni-apis-python.
Tag: ni.measurements.metadata.v1.client/1.1.0 (create on publish)  Target: main
Title: ni.measurements.metadata.v1.client 1.1.0  Not a pre-release.
Publish only after ni.measurements.metadata.v1.proto 1.1.0 is on PyPI.
Reviewer: Priya. Remove this comment before saving the draft.
-->

# ni.measurements.metadata.v1.client 1.1.0

## Changes

- `MetadataStoreClient` exposes the Metadata V1 delete RPCs (#453):
  `delete_*` and `batch_delete_*` methods for UUTs, UUT instances, operators,
  test descriptions, tests, test stations, hardware items, software items,
  test adapters and schemas, plus `batch_delete_aliases`.
- Python 3.15 support added, and Python 3.10 support dropped (#411, #413).
- Requires `ni.measurements.metadata.v1.proto` 1.1.0, which needs
  `protobuf` 5.27.2 or later (#403).

## Compatibility

- Supports CPython 3.11 through 3.15 on Windows and Linux.
- Depends on `ni.measurements.metadata.v1.proto>=1.1.0` and
  `ni.measurementlink.discovery.v1.client>=1.1.0`.
- The delete methods need a Measurement Data Services (MDS) version that
  implements the Metadata V1 delete RPCs.

## Documentation

- [API reference](https://nimeasurementsmetadatav1client.readthedocs.io/en/latest/)
