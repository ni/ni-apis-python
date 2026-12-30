# ni.measurements.metadata.v1.proto 1.1.0 release notes

`ni.measurements.metadata.v1.proto` contains the Python message types and gRPC
stubs for the Measurement Data Services (MDS) Metadata Store API. This release
adds delete operations and is used by the Data Store V2 Python packages for
MDS 9.23.

## New features

- Delete aliases, UUTs, UUT instances, operators, test descriptions, tests,
  test stations, hardware items, software items, test adapters, and schemas,
  one at a time or in batches. Set `force` to also remove references to the
  item, such as from test results.

## Improvements

- Supports Python 3.15.

## Breaking changes

- Applications must use Python 3.11 or later.
- Requires `protobuf` 5.27.2 or later.

## Bug fixes

None.

## References

- [API reference](https://nimeasurementsmetadatav1proto.readthedocs.io/en/latest/)
- [Metadata Store API definition](https://github.com/ni/ni-apis/blob/main/ni/measurements/metadata/v1/metadata_store_service.proto)

## Pull requests

- Upgrade all packages and grpc_generator to use a minimum of protobuf 5 (#403)
- Drop python 3.10 support and add 3.15 support (#411)
- Add delete and batch delete RPCs for Metadata V1 entities (ni-apis update) (#457)
