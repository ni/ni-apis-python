# ni.measurements.data.v2.proto 1.0.0 release notes

`ni.measurements.data.v2.proto` contains the Python message types and gRPC
stubs for the Measurement Data Services (MDS) Data Store V2 API. It replaces
`ni.measurements.data.v1.proto` and works with the Data Store Service in MDS
9.23 or later. The move to V2 is a clean break and doesn't provide access to
data created through the V1 API.

Most applications should use `ni.datastore` 3.0.0 or
`ni.measurements.data.v2.client` 1.0.0 instead of the generated types.

## New features

- Create, read, update, and delete test results, steps, and measurements, one at
  a time or in batches.
- Add and remove metadata on test results and measurements, and conditions on
  steps.
- Store measurement values and limits as scalars, vectors, waveforms, spectrums,
  XY data, or JSON.
- Filter and sort queries with OData expressions, and choose the returned fields
  with a read mask.
- Queries return results in pages. To read every match, repeat the call with the
  returned `next_page_token` until it's empty.

## Improvements

- Filter measurements and steps by scalar measurement and condition values.
- Read a measurement's value and limits in one gRPC call.

## Breaking changes

- Moving from `ni.measurements.data.v1.proto` to
  `ni.measurements.data.v2.proto` requires application changes.
- Existing V1 data isn't migrated. Data written through the V1 API isn't
  visible through the V2 API.
- The MDS 9.23 Data Store Service runs the V2 API by default and doesn't accept
  V1 data clients.
- Applications must use Python 3.11 or later.
- Each step now represents one execution. `parametric_index` has been removed.
- Conditions are now created and changed only through steps.
- Streaming publish and notification services aren't available in V2.
- Monikers are read-only. Clients must send measurement values inline.

## Bug fixes

None. This is the first release of `ni.measurements.data.v2.proto`.

## References

- [API reference](https://nimeasurementsdatav2proto.readthedocs.io/en/latest/)
- [Data Store V2 API definition](https://github.com/ni/ni-apis/blob/main/ni/measurements/data/v2/data_store_service.proto)

## Pull requests

- Add Python Data Store V2 proto and low-level client wrapper (#404)
