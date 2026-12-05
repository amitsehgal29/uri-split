#!/usr/bin/env python3
import io
import json
import os
import tempfile
import unittest

import uri_split as us


SAMPLES = os.path.join(os.path.dirname(__file__), "samples")
URIS = os.path.join(SAMPLES, "uris.txt")


def run_main(argv):
    stdout = io.StringIO()
    stderr = io.StringIO()
    old_out, old_err = us.sys.stdout, us.sys.stderr
    us.sys.stdout, us.sys.stderr = stdout, stderr
    try:
        code = us.main(argv)
    finally:
        us.sys.stdout, us.sys.stderr = old_out, old_err
    err = stderr.getvalue()
    out = stdout.getvalue()
    summary = json.loads(err) if err.strip().startswith("{") else None
    return code, summary, out, err


class ParseTests(unittest.TestCase):
    def test_s3_key_and_partitions(self):
        record = us.parse_uri(
            "s3://lake-raw/orders/dt=2026-12-05/part-0001.parquet", 1
        )
        self.assertTrue(record["parsed"])
        self.assertEqual(record["scheme"], "s3")
        self.assertEqual(record["location"], "lake-raw")
        self.assertEqual(record["path"], "orders/dt=2026-12-05/part-0001.parquet")
        self.assertEqual(record["partitions"], ["dt=2026-12-05"])
        self.assertEqual(record["file"], "part-0001.parquet")

    def test_abfss_container_and_account(self):
        record = us.parse_uri(
            "abfss://raw@storacct.dfs.core.windows.net/clicks/dt=2026-12-05/file.jsonl",
            2,
        )
        self.assertTrue(record["parsed"])
        self.assertEqual(record["scheme"], "abfss")
        self.assertEqual(record["location"], "raw@storacct.dfs.core.windows.net")
        self.assertEqual(record["path"], "clicks/dt=2026-12-05/file.jsonl")
        self.assertEqual(record["partitions"], ["dt=2026-12-05"])
        self.assertEqual(record["file"], "file.jsonl")

    def test_gs_multi_partition_and_hdfs_port(self):
        gs = us.parse_uri("gs://lake-curated/weather/year=2026/month=12/data.json", 3)
        self.assertEqual(gs["partitions"], ["year=2026", "month=12"])
        self.assertEqual(gs["file"], "data.json")
        hdfs = us.parse_uri(
            "hdfs://namenode:8020/user/data/facts/dt=2026-12-04/part-0000.parquet", 4
        )
        self.assertEqual(hdfs["location"], "namenode:8020")
        self.assertEqual(hdfs["partitions"], ["dt=2026-12-04"])

    def test_file_and_https_query(self):
        local = us.parse_uri("file:///data/landing/orders.csv", 5)
        self.assertTrue(local["parsed"])
        self.assertEqual(local["scheme"], "file")
        self.assertEqual(local["location"], "")
        self.assertEqual(local["path"], "/data/landing/orders.csv")
        self.assertEqual(local["file"], "orders.csv")
        http = us.parse_uri(
            "https://api.example.test/v1/orders?page=2&limit=100", 6
        )
        self.assertEqual(http["location"], "api.example.test")
        self.assertEqual(http["path"], "/v1/orders")
        self.assertEqual(http["query"], "page=2&limit=100")
        self.assertEqual(http["file"], "orders")
        self.assertEqual(http["partitions"], [])

    def test_unparsed_and_blank_or_comment_skipped(self):
        self.assertIsNone(us.parse_uri("   ", 1))
        record = us.parse_uri("not a uri", 2)
        self.assertFalse(record["parsed"])
        self.assertEqual(record["scheme"], "")
        records = us.parse_file("# comment\n\ns3://lake-raw/orders/file.csv\n")
        self.assertEqual(len(records), 1)
        self.assertTrue(records[0]["parsed"])
        self.assertEqual(records[0]["line"], 3)


class CliTests(unittest.TestCase):
    def test_sample_flags_unparsed_line(self):
        code, summary, out, _err = run_main([URIS])
        self.assertEqual(code, 1)
        self.assertFalse(summary["ok"])
        self.assertEqual(summary["lines"], 7)
        self.assertEqual(summary["parsed"], 6)
        self.assertEqual(summary["unparsed"], 1)
        self.assertIn("lake-raw", out)
        self.assertIn("dt=2026-12-05", out)
        self.assertIn("year=2026,month=12", out)
        self.assertIn("page=2&limit=100", out)
        self.assertIn("not a uri", out)

    def test_clean_file_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "clean.txt")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("s3://lake-raw/orders/dt=2026-12-05/part-0001.parquet\n")
                handle.write("file:///data/landing/orders.csv\n")
            code, summary, out, _err = run_main([path])
            self.assertEqual(code, 0)
            self.assertTrue(summary["ok"])
            self.assertEqual(summary["lines"], 2)
            self.assertEqual(summary["unparsed"], 0)
            self.assertIn("orders.csv", out)

    def test_missing_file_exits_two(self):
        code, summary, _out, err = run_main(["/tmp/uri-split-missing-no-such-file.txt"])
        self.assertEqual(code, 2)
        self.assertIsNone(summary)
        self.assertIn("error:", err)


if __name__ == "__main__":
    unittest.main()
