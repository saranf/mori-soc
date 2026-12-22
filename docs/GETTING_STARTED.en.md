# Getting Started — Install & Operate MORI (new users)

[한국어](./GETTING_STARTED.md) · **English**

> This single page walks you through the whole journey: installing MORI, learning it in demo mode, and moving to real operations.
> If you already run Zabbix/Wazuh/Fleet and **just want to feed their data into MORI** →
> see the [Connect an existing stack guide](BROWNFIELD_CONNECT.en.md).

---

## 0. What is MORI? (30 seconds)

MORI is an **"evidence layer" that automatically builds up your ISMS-P / ISO 27001 evidence.**
- It sits **read-only on top of** Zabbix, Wazuh, Fleet, Trivy, and Loki, letting you operate assets, vulnerabilities, alerts, incidents, and control implementation
  from a single screen (`/ui`), while recording every change as evidence with **who, when, and what.**
- The "viewing layer" (dashboard visualization) is delegated to Grafana, so MORI can focus on the **evidence you submit to auditors.**

---

## 1. Prerequisites

| Item | Required version | Check |
| --- | --- | --- |
| Docker Engine | 24+ | `docker --version` |
| Docker Compose | v2 (`docker compose`) | `docker compose version` |
| Spare resources | 4 vCPU / 8GB RAM recommended | For the full demo stack |
| Ports | 18000 (MORI), etc. | Configurable in `.env` |

> To just try MORI on its own, all you need is Docker. To bring up the bundled demo (including Zabbix/Fleet/Wazuh),
> make sure you have plenty of memory.

---

## 2. Install & first run (one line)

```bash
git clone https://github.com/saranf/mori-soc.git
cd mori-soc
cp .env.example .env          # Create the config file (works as-is for the demo)
./scripts/mori-start-demo.sh  # Start MORI core + seed sample data
```

- Open **http://localhost:18000/ui** in your browser
- Log in: **`admin` / `1234`** (demo only — always change before production, see §6)

> `mori-start-demo.sh` brings up **only the MORI core (api, worker, postgres)** and loads sample data.
> To also see the bundled demo sources (Zabbix/Fleet/Wazuh):
> ```bash
> docker compose --profile bundled up -d   # Full demo stack
> # Or individually: --profile zabbix / --profile fleet / --profile wazuh
> ```

Stop / restart:
```bash
./scripts/mori-stop-demo.sh     # Stop
docker compose ps               # Check status
docker compose logs -f mori-api # Logs
```

---

## 3. Default accounts & permissions (RBAC)

The demo ships with role-based accounts (all passwords are `1234`, **demo only**).

| Account | Role | What they can see |
| --- | --- | --- |
| `admin` | Administrator | Everything + settings and scoring rationale |
| `security` | Security officer | Risk assessment, control catalog, all evidence |
| `monitor` | Server monitor | Monitoring, assets (mostly read) |
| `auditor` | Auditor | Monitoring, change history (read-only) |
| `helpdesk` | Help desk | **Only the remediation status of my assigned servers** |

> **Risk assessment / control catalog / evidence** are exclusive to admin and security. Infrastructure and help desk
> see only the remediation status of the servers they are responsible for. (Register your assigned servers in Profile to use the "My servers"filter.)

---

## 4. A full operational loop (audit scenario)

1. **Dashboard** — role-based security hero + 24h/12h infrastructure status (alert tiles → source deep-links)
2. **Asset inventory** — Fleet (PCs), Zabbix (servers), Trivy (vulnerabilities) tabs. Filter by team or "my assets only",
   and edit each host's owner and criticality (changes are logged automatically)
3. **Vulnerabilities → Risk assessment** — per-CVE **risk score (1–9)** = impact (criticality) × likelihood (severity).
   Record risk treatment (remediate/accept/transfer/avoid). When admin sets the **DoA (acceptable-risk threshold)** score,
   any risk at or below it is automatically classified as "default accepted".
4. **Compliance → Control catalog** — expand "Detailed analysis" for the **ISMS-P 101 × ISO 194-criteria**
   tree. Click an item to edit its **implementation status (implemented/partially implemented/not implemented/not applicable), owner, improvement plan, and deadline**;
   these **persist across restarts** and leave a change history. One-click **evidence-pack PDF** per control, too.
5. **My assigned servers** — **double-click** a row and the detail modal organizes open items into three buckets — **exception expired, remediation deadline overdue,
   and other risks** — and shows **Zabbix/Grafana/Fleet deep-links** appropriate to the asset type.
6. **Evidence export** — download assets, accounts, logs, vulnerabilities, monthly, and the **6 risk-assessment registers** as CSV/PDF.

---

## 5. Backup & restore

```bash
./scripts/mori-backup.sh    # Create a PostgreSQL logical backup
./scripts/mori-restore.sh   # Restore from a backup
```

- MORI's operational state (owners, remediations, triage, incidents, risk assessments, control implementation status, settings) is all
  **write-through persisted** to PostgreSQL, so it survives restarts and restores. (Schemas `001`–`009`)

### 5-1. Cross-screen number consistency check

```bash
./scripts/mori-consistency-check.sh              # uses the port and admin account from .env (read-only)
./scripts/mori-consistency-check.sh --only I1,I3 # only some invariants
```

Logs in to the running instance, then uses GET requests only to fetch what the screens fetch and checks that the same number
shown on different screens really is the same (invariants I1–I15 and D-05 in `docs/METRICS_MAP.md` §3). It changes nothing
and needs only the host's `python3` (3.9+).

| Output | Exit code | Meaning |
|---|---|---|
| `OK 17 invariants consistent (I1 … D-05)` | 0 | Every screen agrees |
| `VIOLATION I3: overview.critical_vulns vs assets.vulns_open.all.critical: 12 != 9` (one line per violation) | 1 | Which value on which screen differs |
| `ERROR could not reach or log in to …` | 2 | Could not connect or log in — nothing was checked |

- Account: when `MORI_AUTH_ENABLED` is on it logs in with `MORI_ADMIN_USER` / `MORI_ADMIN_PASSWORD` from `.env`. To use a
  dedicated account set `MORI_CHECK_USER` / `MORI_CHECK_PASSWORD` (admin or security role — it must read risk and evidence
  responses). The address is `MORI_BASE_URL`.
- cron example (minute 7 of every hour; quiet when consistent, logged otherwise):
  ```cron
  7 * * * * cd /opt/mori && ./scripts/mori-consistency-check.sh >> /var/log/mori-consistency.log 2>&1 || logger -t mori "consistency check failed (see /var/log/mori-consistency.log)"
  ```
- **On a violation**: (1) run it again — data may have changed between two responses during collection. (2) If it repeats, look
  up the invariant id in `docs/METRICS_MAP.md` §6-3 to see which two fields are compared. (3) `I13` (evidence hash mismatch) and
  `I10` (audit chain broken or unpersisted entries) are **record-integrity** signals, not display errors — check
  `/admin/audit-log/verify` and the evidence record right away. (4) For anything else, file an issue with the output lines
  before using the on-screen numbers as audit material — every number is computed in one place (`services/metrics.py`), so a
  violation is a code defect. There is no alerting integration (use the exit code).

### 5-2. One-off cleanup scripts

These scripts **mark, never delete**, records left behind by past bugs. Neither writes to the database directly: they call the
MORI API as an admin so the change lands in the audit log, and running them again gives the same result.

The API also applies **the same cleanup automatically at every boot** (audit log actor `system`, log line `[boot-cleanup]`), so
report and evidence counts are right as soon as you deploy. To review the targets first, deploy with
`MORI_BOOT_DATA_CLEANUP=false` in `.env`, run `--dry-run` as below, then `--apply`.

```bash
export MORI_URL=http://127.0.0.1:18000 MORI_ADMIN_USER=admin MORI_ADMIN_PASSWORD=…
./scripts/cleanup_duplicate_vulnerabilities.py --dry-run   # target count and per-host counts only (default, changes nothing)
./scripts/cleanup_duplicate_vulnerabilities.py --apply     # mark + audit log VULN_DUPLICATE_MARK
```

| Script | What it marks | Where the result shows |
|---|---|---|
| `cleanup_duplicate_vulnerabilities.py` | Duplicate vulnerability rows created by Trivy rescans before 2026-12-03 (another row for the same host, image, path, package, version and CVE outlived the row) → `resolved_reason = duplicate_superseded` (`schema/037`) | Left out of "Resolved (in period)" and "New in 30d" in the vulnerability and monthly reports; the count appears as "Rescan duplicates excluded". Open vulnerability counts do not change |
| `cleanup_unmapped_snapshots.py` | Automatic snapshots attached to controls with no evidence source or still in draft → reference records (`classification = reference`) | Left out of evidence counts, freshness, the monthly change report and bundles. Audit log `EVIDENCE_RECLASSIFY` |
| `void_invalid_evidence.py` | Evidence created without supporting data → void (`classification = void`): (1) automatic snapshots that record figures for a source that was never connected (Wazuh, Fleet, Loki, …), (2) automatic snapshots that record the generic operational summary unrelated to the control, (3) code reviews of out-of-scope repositories named with `--repo` | Left out of evidence counts, freshness, the monthly change report, bundles and per-control evidence lists. The original record and hash are kept; `GET /controls/evidence/voided` lists them with the reason history. Audit log `EVIDENCE_VOID` |

**Voiding evidence never runs at boot** — it changes the production database, so run it yourself after checking the dry run.

```bash
docker compose exec -T postgres pg_dump -U "$POSTGRES_USER" -t control_evidence "$POSTGRES_DB" > control_evidence.before.sql   # backup
./scripts/void_invalid_evidence.py --dry-run --repo shopping_mall_test     # counts, reasons, controls, before/after "has evidence" lists
./scripts/void_invalid_evidence.py --apply --repo shopping_mall_test --resnapshot
./scripts/void_invalid_evidence.py --undo                                   # roll back (history is kept)
```

- How to read it: the `'증적 있음' 통제: 29개 → 12개` line is the before/after comparison of controls that have evidence. Controls that lose evidence are those whose only basis was an unconnected source or the generic summary. A lower number is expected.
- `--resnapshot` re-takes a snapshot, under the new rule, only for voided controls that have a connected source. New snapshots cite connected sources only and list the others under "근거에서 제외한 소스" (sources left out).
- The decision uses the source connection state at run time. Snapshots of a source that was connected in the past and is disconnected now are not caught.
- To keep out-of-scope repositories from becoming evidence again, narrow `MORI_OIDC_ALLOWED_REPOS` to the repositories under audit.

- Sample output (`--dry-run`; the script prints Korean): `대상(dry-run): 35건 → resolved_reason=duplicate_superseded (삭제 없음), 호스트 2대` (35 target rows, nothing deleted, 2 hosts) / `Trivy 행: 열림 8 · 닫힘 37 (그중 이미 표시됨 0)` (Trivy rows: 8 open, 37 closed, 0 already marked) / per-host counts.
  "closed − targets" is what still counts as resolved afterwards. Targets being most of the closed rows is the expected picture (rescan duplicates); 0 targets means there is nothing to do.
- The full rule is in `./scripts/cleanup_duplicate_vulnerabilities.py --help`. A vulnerability that reappeared after it was closed (fixed, then back) and a row that was closed on its own (a real fix) are not marked.
- Report numbers change once the query cache (`MORI_QUERY_CACHE_TTL`, 10 s by default) expires. Confirm report = screen with `./scripts/mori-consistency-check.sh --only I3`.

---

## 6. Demo → production transition checklist

Be sure to change the following in `.env`.

```bash
# 1) Admin password (required)
MORI_ADMIN_PASSWORD=<strong value>

# 2) Turn on session auth (block unauthenticated access)
MORI_AUTH_ENABLED=true

# 3) DB/service passwords (replace all change_this_*)
MORI_DB_PASSWORD=...
ZABBIX_DB_PASSWORD=...   # Only if using bundled sources
FLEET_DB_PASSWORD=...    # Only if using bundled sources

# 4) Remote ingest token (if using Trivy/CSOP push)
MORI_INGEST_TOKEN=<generate with openssl rand -hex 32>

# 5) Turn off the demo seed (stop injecting sample data)
MORI_DEMO_MODE=false
MORI_DEMO_SEED=0
```

- For detailed server deployment, HTTPS, and operations, see [DEPLOYMENT.md](DEPLOYMENT.md).

---

## 7. Point source-console deep-links at **your own URLs**

The `Zabbix ↗ / Fleet ↗ / Wazuh ↗ / Grafana ↗` buttons throughout the MORI UI link to each source's web console.
The defaults point at MORI's demo server, but you can **freely swap them for your own server URLs** in `.env`.

```bash
MORI_ZABBIX_UI_URL=https://zabbix.your-corp.com    # Leave empty to hide the Zabbix link
MORI_FLEET_UI_URL=https://fleet.your-corp.com      # Leave empty to hide the Fleet link
MORI_WAZUH_UI_URL=https://wazuh.your-corp.com      # Leave empty to hide the Wazuh link
MORI_GRAFANA_URL=https://grafana.your-corp.com     # Leave empty to hide the Grafana link
```

> Only the links matching the source type are shown — Zabbix for servers, Fleet for PCs, and Grafana everywhere.

---

## 8. Common issues

| Symptom | Check |
| --- | --- |
| `/ui` won't open | Whether `mori-api` is healthy via `docker compose ps`; `docker compose logs mori-api` |
| No data after login | Whether the seed ran — re-run `./scripts/mori-seed-sample-data.sh` |
| Deep-links go to the wrong server | Replace `.env`'s `MORI_*_UI_URL` with your own URLs (§7) |
| Port conflict | Change `.env`'s `MORI_API_PORT`, etc., then restart |
| Remote push returns 401/"login" | Confirm `MORI_INGEST_TOKEN` is set and the request-header token matches |

---

## Next steps

- **Already running Zabbix/Wazuh/Fleet** → [Connect an existing stack guide](BROWNFIELD_CONNECT.en.md)
- Attach Zabbix Agent + Trivy to endpoints → [ZABBIX_AGENT_ACTIVE_SETUP.md](ZABBIX_AGENT_ACTIVE_SETUP.md)
- Server deployment, HTTPS, troubleshooting → [DEPLOYMENT.md](DEPLOYMENT.md)
