"""scripts/mori-compose.sh · scripts/lib/compose-env.sh — MORI_API_PORT 에 주소가 섞인 옛 값 호환.

배포 서버 .env 의 MORI_API_PORT=127.0.0.1:18000 이 지금 compose("${MORI_BIND_ADDR}:${MORI_API_PORT}:8000")에서
'invalid IP address: 127.0.0.1:127.0.0.1' 로 배포를 멈춘 일(PR #17 이후)의 재발 방지. 가짜 docker 로 compose 에
넘어가는 환경변수를 확인한다 — 실제 Docker 는 필요 없다.
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_FAKE_DOCKER = '#!/usr/bin/env bash\necho "ARGS=$*"\necho "BIND=${MORI_BIND_ADDR-<unset>}"\necho "PORT=${MORI_API_PORT-<unset>}"\n'


@unittest.skipUnless(shutil.which("bash"), "bash 필요")
class ComposeEnvTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / "scripts" / "lib").mkdir(parents=True)
        for rel in ("scripts/mori-compose.sh", "scripts/lib/compose-env.sh"):
            shutil.copy2(_REPO / rel, self.tmp / rel)
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "docker").write_text(_FAKE_DOCKER)
        (bin_dir / "docker").chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if k not in ("MORI_API_PORT", "MORI_BIND_ADDR")}
        self.env["PATH"] = f"{bin_dir}:{self.env['PATH']}"

    def run_compose(self, dotenv=None, **env):
        if dotenv is not None:
            (self.tmp / ".env").write_text(dotenv)
        proc = subprocess.run(["bash", str(self.tmp / "scripts/mori-compose.sh"), "up", "-d"],
                              capture_output=True, text=True, timeout=20, env={**self.env, **env})
        got = dict(line.split("=", 1) for line in proc.stdout.splitlines() if "=" in line)
        return proc, got

    def test_address_in_port_is_moved_to_bind_addr(self):
        proc, got = self.run_compose("MORI_API_PORT=127.0.0.1:18000\n")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual((got["BIND"], got["PORT"], got["ARGS"]), ("127.0.0.1", "18000", "compose up -d"))
        self.assertIn("MORI_BIND_ADDR=127.0.0.1", proc.stderr)  # .env 를 고치라는 안내

    def test_public_address_is_kept_not_downgraded(self):
        # 주소를 버리지 않는다 — 0.0.0.0 이었으면 그대로 0.0.0.0 (앱의 '이 컴퓨터 안에서만' 판정과 일치)
        _, got = self.run_compose("MORI_API_PORT='0.0.0.0:18000'  # 공개\n")
        self.assertEqual((got["BIND"], got["PORT"]), ("0.0.0.0", "18000"))

    def test_plain_port_is_untouched(self):
        proc, got = self.run_compose("MORI_API_PORT=18000\nMORI_BIND_ADDR=127.0.0.1\n")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual((got["BIND"], got["PORT"]), ("<unset>", "<unset>"))  # compose 가 .env 를 그대로 읽는다
        self.assertEqual(proc.stderr, "")

    def test_no_dotenv(self):
        proc, got = self.run_compose()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual((got["BIND"], got["PORT"]), ("<unset>", "<unset>"))

    def test_shell_env_wins_over_dotenv(self):
        _, got = self.run_compose("MORI_API_PORT=18000\n", MORI_API_PORT="127.0.0.1:28000")
        self.assertEqual((got["BIND"], got["PORT"]), ("127.0.0.1", "28000"))

    def test_conflicting_bind_addr_stops(self):
        proc, got = self.run_compose("MORI_API_PORT=0.0.0.0:18000\nMORI_BIND_ADDR=127.0.0.1\n")
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn("ARGS", got)  # compose 를 부르지 않는다
        self.assertIn("MORI_BIND_ADDR=127.0.0.1", proc.stderr)

    def test_same_bind_addr_is_fine(self):
        proc, got = self.run_compose("MORI_API_PORT=127.0.0.1:18000\nMORI_BIND_ADDR=127.0.0.1\n")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual((got["BIND"], got["PORT"]), ("127.0.0.1", "18000"))


class ComposeCallersWiredTest(unittest.TestCase):
    """docker compose 를 부르는 스크립트·배포 워크플로가 모두 호환 처리를 거친다."""

    def test_scripts_source_compose_env(self):
        missing = [p.name for p in sorted((_REPO / "scripts").glob("*.sh"))
                   if p.name != "mori-compose.sh" and "docker compose" in p.read_text()
                   and "mori_compose_env" not in p.read_text()]
        self.assertEqual(missing, [])

    def test_scripts_resource_after_reloading_dotenv(self):
        # .env 를 다시 source 하면 옛 값이 되살아나므로 그 뒤에 한 번 더 불러야 한다
        for p in sorted((_REPO / "scripts").glob("*.sh")):
            lines = p.read_text().splitlines()
            loads = [i for i, ln in enumerate(lines)
                     if not ln.lstrip().startswith("#") and ("source .env" in ln or ". ./.env" in ln)]
            if loads:
                after = [ln for ln in lines[loads[-1]:] if ln.strip().startswith("mori_compose_env")]
                self.assertTrue(after, f"{p.name}: .env 를 읽은 뒤 mori_compose_env 를 다시 부르지 않는다")

    def test_deploy_workflow_uses_wrapper(self):
        wf = (_REPO / ".github/workflows/deploy.yml").read_text()
        self.assertNotIn("docker compose", wf)
        self.assertIn("./scripts/mori-compose.sh up -d --build", wf)


if __name__ == "__main__":
    unittest.main()
