# Bundle format

Refract project bundles are ZIP files with a `manifest.json` file. The manifest lists every file in the bundle with its size and SHA-256 checksum. The bundle also contains `project.json`, table files, and custom equation files.

## Versioning

The manifest `version` field starts at `1`. New bundle versions must add new fields without removing old fields. Readers must ignore unknown fields.

## Migration

When the bundle format changes, add a new version number and keep a reader for the previous version. The import endpoint accepts older versions and upgrades them in memory before restore. Checksums are verified for every listed file before any data is written.

## Restore size limit

Bundles larger than 50 MB are rejected before parsing, with a clear error.

## Restore verification

Restore checks table columns, rows, and graph settings against the bundle after writing. If any value differs, the restore is rolled back and the request fails.