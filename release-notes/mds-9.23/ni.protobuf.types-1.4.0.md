# ni.protobuf.types 1.4.0 release notes

`ni.protobuf.types` contains the shared protobuf types for NI gRPC APIs, such
as scalars, vectors, waveforms, and precision timestamps, and functions that
convert them to and from Python types. This release is used by the Data Store
V2 Python packages for Measurement Data Services (MDS) 9.23.

## New features

None.

## Improvements

- Supports Python 3.15.

## Breaking changes

- Applications must use Python 3.11 or later.
- Requires `protobuf` 5.27.2 or later.

## Bug fixes

- `hightime_datetime_to_protobuf` now accepts `hightime.datetime` values in any
  time zone and converts them to UTC. Before, non-UTC values raised an error.

## References

- [API reference](https://niprotobuftypes.readthedocs.io/en/latest/)

## Pull requests

- Upgrade all packages and grpc_generator to use a minimum of protobuf 5 (#403)
- Drop python 3.10 support and add 3.15 support (#411)
- Allow hightime_datetime_to_protobuf to accept non utc timezones (#395)
