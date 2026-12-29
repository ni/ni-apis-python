<!--
Draft GitHub release body for ni/ni-apis-python.
Tag: ni.protobuf.types/1.4.0 (create on publish)  Target: main
Title: ni.protobuf.types 1.4.0  Not a pre-release.
Reviewer: Priya. Remove this comment before saving the draft.
-->

# ni.protobuf.types 1.4.0

## Changes

- `hightime_datetime_to_protobuf` accepts timezone-aware `hightime.datetime`
  values in any time zone and converts them to UTC (#395).
- Python 3.15 support added, and Python 3.10 support dropped (#411, #413).
- The minimum `protobuf` version is now 5.27.2 (was 4.21), and the generated
  code was regenerated for protobuf 5 (#403).

## Compatibility

- Supports CPython 3.11 through 3.15 on Windows and Linux.
- Depends on `protobuf>=5.27.2`, `nitypes>=1.1.0` and `hightime>=1.0.0`.

## Documentation

- [API reference](https://niprotobuftypes.readthedocs.io/en/latest/)
