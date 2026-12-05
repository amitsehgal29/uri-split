# uri-split

Split storage and HTTP URIs into useful parts.

Each non-empty, non-comment line is parsed into a scheme, a location
(bucket, host, or `container@account`), a path, hive-style partition
fields (`dt=2026-12-05`, `year=2026/month=12`), a filename, and a query
string. Object-store keys are shown without a leading slash; `file:`
and `http(s):` paths keep theirs. A JSON summary is printed to stderr.
The process exits 1 when any line cannot be parsed.

Standard library only. Requires Python 3. Lines that start with `#` are
skipped. A line counts as parsed when it has a `scheme://` (or `file:`)
prefix and either a location or a path.

## How to run

Parse a list of URIs:

```bash
python3 uri_split.py samples/uris.txt
```

Run the tests:

```bash
python3 -m unittest -v
```

## Example output

From a real run of

`python3 uri_split.py samples/uris.txt`.

The JSON summary is written to stderr; the field table is written to
stdout. The exit code is 1 because line 7 is not a URI. The other six
lines yield a scheme, location, path, and any hive partitions or query
string found on that line. Line 1 is a comment and is skipped.

```
{
  "uris": "samples/uris.txt",
  "lines": 7,
  "parsed": 6,
  "unparsed": 1,
  "ok": false
}
line  scheme  location                           path                                             partitions          file               query             parsed
2     s3      lake-raw                           orders/dt=2026-12-05/part-0001.parquet           dt=2026-12-05       part-0001.parquet                    yes   
3     gs      lake-curated                       weather/year=2026/month=12/data.json             year=2026,month=12  data.json                            yes   
4     abfss   raw@storacct.dfs.core.windows.net  clicks/dt=2026-12-05/file.jsonl                  dt=2026-12-05       file.jsonl                           yes   
5     file                                       /data/landing/orders.csv                                             orders.csv                           yes   
6     https   api.example.test                   /v1/orders                                                           orders             page=2&limit=100  yes   
7                                                not a uri                                                                                                 no    
8     hdfs    namenode:8020                      user/data/facts/dt=2026-12-04/part-0000.parquet  dt=2026-12-04       part-0000.parquet                    yes   
```
