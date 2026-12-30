# ni.measurements.data.v2.client 1.0.0 release notes

`ni.measurements.data.v2.client` is the Python gRPC client for the Measurement
Data Services (MDS) Data Store V2 API. It replaces
`ni.measurements.data.v1.client` and works with the Data Store Service in MDS
9.23 or later. The move to V2 is a clean break and doesn't provide access to
data created through the V1 API.

For Python objects instead of protobuf messages, use `ni.datastore` 3.0.0,
which is built on this client.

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
- The client finds the Data Store Service through the NI Discovery Service, or
  uses a gRPC channel that you provide. Use it as a context manager to close its
  channels.

## Improvements

- Filter measurements and steps by scalar measurement and condition values.
- Read a measurement's value and limits in one call with
  `read_measurement_values`.

## Breaking changes

- Moving from `ni.measurements.data.v1.client` to
  `ni.measurements.data.v2.client` requires application changes.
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

None. This is the first release of `ni.measurements.data.v2.client`.

## References

- [API reference](https://nimeasurementsdatav2client.readthedocs.io/en/latest/)
- [Python examples](https://github.com/ni/datastore-python/tree/main/examples)
- [Data Store V2 API definition](https://github.com/ni/ni-apis/blob/main/ni/measurements/data/v2/data_store_service.proto)

## Pull requests

- Add Python Data Store V2 proto and low-level client wrapper (#404)
- Update Data V2 Client to depend on latest Data V2 Proto (#463)
