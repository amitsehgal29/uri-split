#!/usr/bin/env python3
"""uri-split: split storage and HTTP URIs into useful parts.

Standard library only. Each non-empty line is parsed into a scheme,
location (bucket, host, or container@account), path, hive-style
partition fields, filename, and query string. A JSON summary is printed
to stderr. The process exits 1 when any line cannot be parsed.
"""
import argparse
import json
import re
import sys
from urllib.parse import unquote, urlparse


PART_RE = re.compile(r"(?:^|/)([A-Za-z_][A-Za-z0-9_]*)=([^/]+)")
OBJECT_SCHEMES = frozenset(
    ("s3", "s3a", "s3n", "gs", "gcs", "hdfs", "abfss", "abfs", "wasbs", "wasb", "adl")
)


def hive_partitions(path):
    parts = []
    seen = set()
    for key, value in PART_RE.findall(path or ""):
        if key in seen:
            continue
        seen.add(key)
        parts.append("%s=%s" % (key, unquote(value)))
    return parts


def filename_of(path):
    if not path:
        return ""
    base = path.rstrip("/").split("/")[-1]
    if not base or "=" in base:
        return ""
    return unquote(base)


def display_path(scheme, path):
    if not path:
        return ""
    if scheme in OBJECT_SCHEMES:
        return unquote(path.lstrip("/"))
    return unquote(path)


def parse_uri(text, line_no):
    raw = text.strip()
    record = {
        "line": line_no,
        "scheme": "",
        "location": "",
        "path": "",
        "partitions": [],
        "file": "",
        "query": "",
        "parsed": False,
        "raw": raw,
    }
    if not raw:
        return None

    parsed = urlparse(raw)
    scheme = (parsed.scheme or "").lower()
    has_sep = "://" in raw or scheme == "file"
    if not scheme or not has_sep:
        record["path"] = raw
        return record

    record["scheme"] = scheme
    record["location"] = parsed.netloc
    record["path"] = display_path(scheme, parsed.path)
    record["partitions"] = hive_partitions(parsed.path)
    record["file"] = filename_of(parsed.path)
    record["query"] = parsed.query
    # A URI is parsed when it has a scheme and either a location or a path
    # (file:///tmp/x has an empty netloc; s3://bucket has an empty path).
    record["parsed"] = bool(record["location"] or record["path"])
    return record


def parse_file(text):
    records = []
    for index, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        record = parse_uri(line, index)
        if record is not None:
            records.append(record)
    return records


def format_parts(parts):
    return ",".join(parts)


def row_dict(record):
    return {
        "line": str(record["line"]),
        "scheme": record["scheme"],
        "location": record["location"],
        "path": record["path"],
        "partitions": format_parts(record["partitions"]),
        "file": record["file"],
        "query": record["query"],
        "parsed": "yes" if record["parsed"] else "no",
    }


def render_table(rows, columns):
    if not rows:
        return ""
    labels = [col[0] for col in columns]
    getters = [col[1] for col in columns]
    str_rows = []
    widths = [len(label) for label in labels]
    for row in rows:
        values = [str(getter(row)) for getter in getters]
        str_rows.append(values)
        for index, value in enumerate(values):
            if len(value) > widths[index]:
                widths[index] = len(value)
    header = "  ".join(label.ljust(widths[i]) for i, label in enumerate(labels))
    lines = [header]
    for values in str_rows:
        lines.append("  ".join(value.ljust(widths[i]) for i, value in enumerate(values)))
    return "\n".join(lines)


def table_columns():
    return [
        ("line", lambda r: r["line"]),
        ("scheme", lambda r: r["scheme"]),
        ("location", lambda r: r["location"]),
        ("path", lambda r: r["path"]),
        ("partitions", lambda r: r["partitions"]),
        ("file", lambda r: r["file"]),
        ("query", lambda r: r["query"]),
        ("parsed", lambda r: r["parsed"]),
    ]


def load_text(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def build_parser():
    parser = argparse.ArgumentParser(
        description="Split storage and HTTP URIs into scheme, path, and partition fields."
    )
    parser.add_argument("uris", help="text file with one URI per line")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = load_text(args.uris)
        records = parse_file(text)
    except (OSError, ValueError) as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2

    parsed = sum(1 for record in records if record["parsed"])
    unparsed = len(records) - parsed
    rows = [row_dict(record) for record in records]
    summary = {
        "uris": args.uris,
        "lines": len(records),
        "parsed": parsed,
        "unparsed": unparsed,
        "ok": unparsed == 0,
    }
    sys.stderr.write(json.dumps(summary, indent=2) + "\n")

    if not rows:
        sys.stdout.write("no URIs found\n")
    else:
        table = render_table(rows, table_columns())
        if table:
            sys.stdout.write(table + "\n")
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
