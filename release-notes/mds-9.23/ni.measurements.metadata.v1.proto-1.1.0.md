<!--
Draft GitHub release body for ni/ni-apis-python.
Tag: ni.measurements.metadata.v1.proto/1.1.0 (create on publish)  Target: main
Title: ni.measurements.metadata.v1.proto 1.1.0  Not a pre-release.
Reviewer: Priya. Remove this comment before saving the draft.
-->

# ni.measurements.metadata.v1.proto 1.1.0

## Changes

- Delete and batch delete RPCs added to `MetadataStoreService` for aliases,
  UUTs, UUT instances, operators, test descriptions, tests, test stations,
  hardware items, software items, test adapters and schemas, with their
  request and response messages. Delete requests have an optional `force`
  field. Delete RPCs need a Measurement Data Services (MDS) version that
  implements them (#457).
- Python 3.15 support added, and Python 3.10 support dropped (#411, #413).
- The minimum `protobuf` version is now 5.27.2, and the generated code was
  regenerated for protobuf 5 (#403).

No existing messages or RPCs were removed.

## Compatibility

- Supports CPython 3.11 through 3.15 on Windows and Linux.
- Depends on `protobuf>=5.27.2`.

## Documentation

- [API reference](https://nimeasurementsmetadatav1proto.readthedocs.io/en/latest/)
