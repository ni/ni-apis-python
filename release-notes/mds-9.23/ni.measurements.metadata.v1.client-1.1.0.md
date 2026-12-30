# ni.measurements.metadata.v1.client 1.1.0 release notes

`ni.measurements.metadata.v1.client` is the Python gRPC client for the
Measurement Data Services (MDS) Metadata Store API. This release adds delete
methods and is used by `ni.datastore` 3.0.0.

## New features

- Delete aliases, UUTs, UUT instances, operators, test descriptions, tests,
  test stations, hardware items, software items, test adapters, and schemas,
  one at a time or in batches, with the `delete_*` and `batch_delete_*`
  methods. Set `force` to also remove references to the item, such as from
  test results.

## Improvements

- Supports Python 3.15.

## Breaking changes

- Applications must use Python 3.11 or later.
- Requires `ni.measurements.metadata.v1.proto` 1.1.0 or later, which needs
  `protobuf` 5.27.2 or later.

## Bug fixes

None.

## References

- [API reference](https://nimeasurementsmetadatav1client.readthedocs.io/en/latest/)
- [Metadata Store API definition](https://github.com/ni/ni-apis/blob/main/ni/measurements/metadata/v1/metadata_store_service.proto)

## Pull requests

- Upgrade all packages and grpc_generator to use a minimum of protobuf 5 (#403)
- Drop python 3.10 support and add 3.15 support (#411)
- Expose Metadata V1 delete RPCs in the Python client (#453)
