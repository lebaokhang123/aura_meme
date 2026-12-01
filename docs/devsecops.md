# DevSecOps

The existing Windows backend, frontend unit/build, and browser checks continue to run in CI. The DevSecOps workflow adds four Linux checks.

| Check | What it verifies |
| --- | --- |
| PostgreSQL disposable integration (Linux) | Alembic upgrade and the generic PostgreSQL suite against a fresh network-isolated PostgreSQL cluster. A separate harness runs the Final Polish cases with committed data. |
| Runtime images, production guards and SBOM | Builds the backend, production Nginx frontend and bundled PostgreSQL images. Exercises HTTPS, forwarded headers, origin, cookie, founder, database roles and readiness. Scans each image and audits installed Python dependencies. |
| Source secrets and filesystem scan | Runs Gitleaks on the tracked tree and introduced commits. Reports Trivy filesystem dependency findings and gates HIGH/CRITICAL infrastructure misconfigurations. |
| npm runtime and development advisories | Audits the frontend lockfile with and without dev dependencies. |

The image scan fails on every HIGH or CRITICAL vulnerability, including entries without a vendor fix. Python runtime advisories fail the check at every severity because pip-audit does not return severity. npm HIGH/CRITICAL advisories in the runtime dependency tree fail the check. Test-only Python and dev-only npm advisories are reported separately. Filesystem dependency findings include mixed scope and are diagnostic. The infrastructure gate fails on HIGH/CRITICAL misconfigurations. Runtime image scanning requires a recognized Alpine OS and a populated OS package inventory. Scanner errors, invalid output and Gitleaks matches fail their respective checks. CycloneDX SBOMs for the three runtime images are retained for seven days. Gitleaks logs are redacted.

On Linux, from the repo root, run the PostgreSQL job’s two image-build steps before invoking the first two commands. Build the runtime image tags in the workflow before invoking the last two commands.

~~~bash
bash .github/scripts/postgres-integration.sh aurameme-ci-postgres:local
python3 -B backend/tests/run_final_polish_disposable.py --image aurameme-ci-postgres:local --postgres-image aurameme-ci-postgres-runtime:local
bash .github/scripts/production-smoke.sh
bash .github/scripts/postgres-alpine-restore.sh
~~~

The generic suite leaves out four H01-seeded scenario files and the Vault 12-point acceptance file, which requires an explicit isolated clone and a 75-item catalog copy. The existing opt-in tests remain subject to their database and provider guards. Pytest reports skips and failures, and any unexpected failure fails the job. Use synthetic data on CI and keep private staging fixtures on the owner's systems.

After the new jobs are stable, consider adding the four named checks above to branch protection through normal owner review. The workflow itself does not change branch protection or deploy.
## Image provenance and database cutover

The backend uses Docker Official Image Python 3.12.16 on Alpine 3.24. PostgreSQL uses Docker Official Image 17.12 on Alpine 3.24. Each Dockerfile pins the published OCI index digest. Review the upstream revision and per-platform build attestation when refreshing a digest. Rebuild, scan and run the affected tests at every refresh. Keep PostgreSQL and its native libraries intact. The bundled database starts as postgres, so its previous root privilege-drop helper is unnecessary. See the [PostgreSQL 17.12 release notes](https://www.postgresql.org/docs/release/17.12/) and the [Alpine support schedule](https://alpinelinux.org/releases/).

For a future cutover from a Debian cluster, retain the original deployment and volume for rollback. Prepare a fresh Alpine cluster. Take a custom-format logical backup and verify its checksum and table of contents. Review encoding, collation providers, extensions, owners and grants before restore. Use the target role for restored objects and verify row counts, Unicode sort behavior, Alembic revision, application readiness and persistence before cutover. The CI rehearsal works with synthetic databases and fresh volumes. It checks UTF-8, Vietnamese ICU ordering and rejection of unmarked PGDATA. Any staging or production cutover requires a separate deployment decision.
