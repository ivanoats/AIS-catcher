# Local PMTiles for viewer plugins

Add the following options to the viewer on a receiver. Replace the two paths
with your archive and a plugin that understands its tile format and layers.

```sh
-N 8100 BIND 127.0.0.1 PMTILES /charts/local.pmtiles PLUGIN /charts/map.js
```

The corresponding viewer setting in JSON is `"pmtiles": "/charts/local.pmtiles"`.
A comma-separated list assigns slots in order, starting at zero. A missing file
or a file without a PMTiles v3 signature leaves its slot unavailable. Check
startup logs for errors. The server checks the header size and signature only.
Use an immutable archive and restart after replacing it.

The viewer serves the first file at `pmtiles/0.pmtiles` relative to the viewer.
For example, a plugin bundling the JavaScript PMTiles reader can use
`new PMTiles(new URL('pmtiles/0.pmtiles', document.baseURI).href)`.
The plugin handles tile selection, decoding and styling. The server has no
PMTiles library dependency. The setting alone adds no layer to the map.

Anyone with viewer access can download the entire archive. Use loopback for
private charts. Only the configured slots resolve to files. GET supports a
single byte range (including suffix and open-ended ranges), with 206 for a
partial response and 416 for invalid, multiple or unsatisfiable byte ranges.
HEAD returns the full size. A changed If-Range validator causes a full GET.
The server streams unmodified bytes in chunks of at most 64 KiB.

Run `python3 scripts/test-pmtiles.py` from the repository root after building.
