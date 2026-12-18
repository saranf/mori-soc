import json
import tempfile
import unittest
from datetime import datetime, timezone

from mori_soc.collectors import TrivyCollector


class TrivyCollectorTests(unittest.TestCase):
    def test_collect_and_normalize_inline_report(self) -> None:
        report = {
            "CreatedAt": "2026-03-24T10:00:00Z",
            "ArtifactName": "srv-01",
            "ArtifactType": "filesystem",
            "Results": [
                {
                    "Target": "/",
                    "Class": "os-pkgs",
                    "Type": "ubuntu",
                    "Vulnerabilities": [
                        {
                            "VulnerabilityID": "CVE-2026-0001",
                            "PkgName": "openssl",
                            "InstalledVersion": "1.0.0",
                            "FixedVersion": "1.0.1",
                            "Severity": "CRITICAL",
                        }
                    ],
                }
            ],
        }
        collector = TrivyCollector(reports=[report], host_aliases=["srv-01", "10.0.0.10"], hostname="srv-01")

        records = list(collector.collect())
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].observed_at, datetime(2026, 3, 24, 10, 0, tzinfo=timezone.utc))
        self.assertIn("srv-01", records[0].host_aliases)
        self.assertIn("10.0.0.10", records[0].host_aliases)

        normalized = list(collector.normalize(records[0]))[0]
        self.assertEqual(normalized.entity_type, "vulnerability")
        self.assertEqual(normalized.source, "trivy")
        self.assertEqual(normalized.normalized["cve"], "CVE-2026-0001")
        self.assertEqual(normalized.normalized["package_name"], "openssl")
        self.assertEqual(normalized.normalized["severity"], "critical")

    def test_collect_report_from_file_path(self) -> None:
        report = {
            "CreatedAt": "2026-03-24T10:00:00Z",
            "ArtifactName": "image:latest",
            "ArtifactType": "container_image",
            "Results": [{"Target": "image:latest", "Vulnerabilities": [{"VulnerabilityID": "CVE-2026-0002", "PkgName": "libssl", "InstalledVersion": "2.0", "Severity": "HIGH"}]}],
        }
        with tempfile.NamedTemporaryFile("w+", suffix=".json") as handle:
            json.dump(report, handle)
            handle.flush()

            collector = TrivyCollector(report_paths=[handle.name])
            records = list(collector.collect())

        self.assertEqual(len(records), 1)
        self.assertIn("image:latest", records[0].host_aliases)

    # ── 식별: 스캔마다 바뀌는 경로 조각은 id 에 넣지 않는다 ───────────────────────────────
    def _fs_report(self, layer: str, created: str = "2026-12-01T00:00:00Z") -> dict:
        path = f"var/lib/docker/overlay2/{layer}/diff/usr/local/bin/app"
        return {"CreatedAt": created, "ArtifactName": "/", "ArtifactType": "filesystem",
                "Results": [{"Target": path, "Class": "lang-pkgs", "Type": "gobinary", "Vulnerabilities": [
                    {"VulnerabilityID": "CVE-2026-0003", "PkgName": "stdlib", "InstalledVersion": "1.21.0",
                     "PkgPath": path, "Severity": "HIGH"}]}]}

    def _ids(self, report: dict) -> list[str]:
        c = TrivyCollector(reports=[report], hostname="rohee")
        return [env.entity_id for rec in c.collect() for env in c.normalize(rec)]

    def test_container_layer_id_does_not_change_the_vuln_id(self) -> None:
        first = self._ids(self._fs_report("0123456789abcdef0123456789abcdef"))
        again = self._ids(self._fs_report("fedcba9876543210fedcba9876543210", created="2026-12-02T00:00:00Z"))
        self.assertEqual(first, again)   # 레이어 id 가 바뀌어도(이미지 갱신 · 컨테이너 재생성) 같은 취약점은 같은 id

    def test_ordinary_paths_keep_their_ids(self) -> None:
        from mori_soc.collectors.trivy import stable_path
        for path in ("usr/lib/python3/dist-packages/x/METADATA", "/", "srv/app/package-lock.json", "image:latest (alpine 3.19)"):
            self.assertEqual(stable_path(path), path)   # 조각이 없는 경로는 그대로 — 기존 id 가 바뀌지 않는다
        self.assertIsNone(stable_path(None))

    def test_volatile_segments_are_replaced(self) -> None:
        from mori_soc.collectors.trivy import stable_path
        cases = {
            "var/lib/docker/overlay2/0123456789abcdef0123/merged/app/go.sum": "<container>/app/go.sum",
            "/var/lib/docker/overlay2/0123456789abcdef0123-init/diff/bin/x": "/<container>/bin/x",
            "var/lib/containerd/io.containerd.snapshotter.v1.overlayfs/snapshots/412/fs/usr/bin/x": "<container>/usr/bin/x",
            "proc/31337/root/usr/bin/x": "<container>/usr/bin/x",
            "var/lib/kubelet/pods/0a1b2c3d-0000-1111-2222-333344445555/volumes/x": "<container>/volumes/x",
        }
        for raw, want in cases.items():
            self.assertEqual(stable_path(raw), want, raw)

    def test_raw_payload_keeps_the_original_path(self) -> None:
        c = TrivyCollector(reports=[self._fs_report("0123456789abcdef0123456789abcdef")], hostname="rohee")
        env = next(env for rec in c.collect() for env in c.normalize(rec))
        self.assertIn("0123456789abcdef0123456789abcdef", env.raw_payload["target"])   # 증적 원본은 그대로


if __name__ == "__main__":
    unittest.main()