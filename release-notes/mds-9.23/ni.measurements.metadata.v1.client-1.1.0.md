<!--
Draft GitHub release body for ni/ni-apis-python.
Tag: ni.measurements.metadata.v1.client/1.1.0 (create on publish)  Target: main
Title: ni.measurements.metadata.v1.client 1.1.0  Not a pre-release.
Publish only after ni.measurements.metadata.v1.proto 1.1.0 is on PyPI.
Format matches earlier ni-apis-python releases (draft_release.yml output):
"# Changes" with PR titles for this package only.
Reviewer: Priya. Remove this comment before saving the draft.
-->

# Changes

- Upgrade all packages and grpc_generator to use a minimum of protobuf 5 (#403)
- Drop python 3.10 support and add 3.15 support (#411)
- Add delete and batch delete methods to `MetadataStoreClient` (#453)
