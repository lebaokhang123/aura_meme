# DevSecOps

The existing Windows backend, frontend unit/build, and browser checks continue to run in CI. The DevSecOps workflow adds four Linux checks.

| Check | What it verifies |
| --- | --- |
| PostgreSQL disposable integration (Linux) | Alembic upgrade and the generic PostgreSQL suite against a fresh network-isolated PostgreSQL cluster. A separate harness runs the Final Polish cases with committed data. |
| Runtime images, production guards and SBOM | Builds the backend, production Nginx frontend and bundled PostgreSQL images. Exercises HTTPS, forwarded headers, origin, cookie, founder, database roles and readiness. Scans each image and audits installed Python dependencies. |
| Source secrets and filesystem scan | Runs Gitleaks on the tracked tree and introduced commits. Reports Trivy filesystem vulnerabilities and infrastructure misconfigurations. |
| npm runtime and development advisories | Audits the frontend lockfile with and without dev dependencies. |

The image scan fails on every HIGH or CRITICAL vulnerability, including entries without a vendor fix. Python runtime advisories fail the check at every severity because pip-audit does not return severity. npm HIGH/CRITICAL advisories in the runtime dependency tree fail the check. Test-only Python and dev-only npm advisories are reported separately. The filesystem report includes mixed scope and is diagnostic. Scanner errors, invalid output and Gitleaks matches fail their respective checks. CycloneDX SBOMs for the three runtime images are retained for seven days. Gitleaks logs are redacted.

On Linux, from the repo root, run the PostgreSQL job's image-build step before invoking the first two commands. Build the production image tags in the workflow before invoking the third command.

~~~bash
bash scripts/ci/postgres-integration.sh aurameme-ci-postgres:local
python3 -B backend/tests/run_final_polish_disposable.py --image aurameme-ci-postgres:local
bash scripts/ci/production-smoke.sh
~~~

The generic suite leaves out four H01-seeded scenario files and the Vault 12-point acceptance file, which requires an explicit isolated clone and a 75-item catalog copy. The existing opt-in tests remain subject to their database and provider guards. Pytest reports skips and failures, and any unexpected failure fails the job. Use synthetic data on CI and keep private staging fixtures on the owner's systems.

After the new jobs are stable, consider adding the four named checks above to branch protection through normal owner review. The workflow itself does not change branch protection or deploy.