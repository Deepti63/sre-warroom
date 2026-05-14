"""
Fake Azure DevOps pipeline failure alerts for local testing.

Each incident follows the PagerDuty-style schema used by the War Room agents:
  incident_id, title, severity_hint, affected_services, annotations

The `annotations` dict always includes summary + description, plus Azure DevOps-
specific fields: pipeline_id, build_id, branch, repo, stage, error_code.
"""

INCIDENTS: list[dict] = [
    # ── P1 ────────────────────────────────────────────────────────────────────
    {
        "incident_id": "INC-AZ-001",
        "title": "ado-pipeline: P1 – Production release pipeline stuck in 'Waiting for agent'",
        "severity_hint": "P1",
        "affected_services": ["release-pipeline", "ado-agent-pool", "prod-aks-deploy"],
        "annotations": {
            "summary": (
                "The 'prod-release' Azure DevOps pipeline has been stuck in "
                "'Waiting for agent' for 42 minutes. All self-hosted agents in "
                "pool 'prod-linux-pool' are offline. A hotfix deploy is blocked."
            ),
            "description": (
                "Queue depth: 8 pending jobs. Last successful agent heartbeat: "
                "2026-05-14T08:12:00Z. Agent VMs show 'Stopped' state in Azure "
                "Portal. Auto-scaling policy failed to launch replacement VMs – "
                "quota limit hit (current: 20/20 vCPUs D4s_v3). "
                "AKS prod namespace has 3 pods in ImagePullBackOff awaiting the "
                "blocked image push."
            ),
            "pipeline_id": "prod-release",
            "build_id": "20260514.88",
            "branch": "refs/heads/main",
            "repo": "contoso/platform",
            "stage": "Deploy-Prod",
            "error_code": "AGENT_POOL_EXHAUSTED",
        },
    },
    {
        "incident_id": "INC-AZ-002",
        "title": "ado-pipeline: P1 – Build pipeline OOM-killed; artifact publish never ran",
        "severity_hint": "P1",
        "affected_services": ["build-pipeline", "artifact-feed", "payment-service"],
        "annotations": {
            "summary": (
                "Build pipeline 'payment-svc-ci' was killed mid-step by the "
                "container runtime (OOM). The NuGet artifact was never published "
                "to the internal feed. Three downstream release pipelines are "
                "blocked on the missing artifact version 4.17.2."
            ),
            "description": (
                "Build agent container exited with code 137 (OOMKilled) during "
                "the 'dotnet publish -c Release' step. Container memory limit: "
                "2 Gi. Observed peak RSS: 2.1 Gi (source maps + Roslyn analyzers). "
                "Artifact feed 'contoso-nuget' shows last published: 4.17.1 "
                "(48 h ago). Release pipelines waiting: payment-release, "
                "billing-release, fraud-svc-release."
            ),
            "pipeline_id": "payment-svc-ci",
            "build_id": "20260514.31",
            "branch": "refs/heads/release/4.17",
            "repo": "contoso/payment-service",
            "stage": "Build-and-Publish",
            "error_code": "OOM_KILLED_137",
        },
    },

    # ── P2 ────────────────────────────────────────────────────────────────────
    {
        "incident_id": "INC-AZ-003",
        "title": "ado-pipeline: P2 – Integration test stage failing with 503 on test API gateway",
        "severity_hint": "P2",
        "affected_services": ["integration-test-pipeline", "api-gateway-test", "user-service"],
        "annotations": {
            "summary": (
                "The integration-test stage of 'user-svc-ci' has been returning "
                "HTTP 503 from the test API gateway for the last 25 minutes. "
                "18/20 test suite runs have failed, blocking PR merges for "
                "the user-service team."
            ),
            "description": (
                "Error pattern: POST /api/v2/users → 503 Service Unavailable "
                "(upstream connect error or disconnect/reset before headers). "
                "Envoy access logs show 0 healthy upstream endpoints for "
                "cluster 'user-svc-test'. Last healthy: T-27m. "
                "Kubernetes: user-svc-test deployment has 0/2 pods ready "
                "(CrashLoopBackOff, exit 1). Recent change: Helm chart "
                "values updated in PR #441 (wrong readinessProbe path)."
            ),
            "pipeline_id": "user-svc-ci",
            "build_id": "20260514.55",
            "branch": "refs/heads/feature/profile-v2",
            "repo": "contoso/user-service",
            "stage": "Integration-Tests",
            "error_code": "UPSTREAM_503",
        },
    },
    {
        "incident_id": "INC-AZ-004",
        "title": "ado-pipeline: P2 – Terraform apply stage timeout; infra partially provisioned",
        "severity_hint": "P2",
        "affected_services": ["infra-pipeline", "terraform-state", "azure-sql-staging"],
        "annotations": {
            "summary": (
                "The 'terraform apply' step in 'infra-staging-deploy' timed out "
                "after 60 minutes. Azure SQL Managed Instance is in a "
                "'Creating' state with no forward progress. Pipeline left "
                "partial resources in the staging resource group."
            ),
            "description": (
                "Terraform exit code: 1 (timeout). Last log line: "
                "'Still creating... [58m10s elapsed]' for "
                "azurerm_mssql_managed_instance.staging. "
                "ARM deployment 'mi-staging-20260514' shows ProvisioningState: "
                "Running (>60 min, expected <30 min). "
                "Terraform state: resource locked by run ID run-abc123 "
                "(stale lock, pipeline was cancelled). "
                "Risk: partial infra may block next apply or incur cost."
            ),
            "pipeline_id": "infra-staging-deploy",
            "build_id": "20260514.12",
            "branch": "refs/heads/infra/sql-mi-upgrade",
            "repo": "contoso/infrastructure",
            "stage": "Terraform-Apply",
            "error_code": "TERRAFORM_TIMEOUT",
        },
    },
    {
        "incident_id": "INC-AZ-005",
        "title": "ado-pipeline: P2 – Docker push failing; ACR rate-limit hit on staging builds",
        "severity_hint": "P2",
        "affected_services": ["staging-build-pipeline", "azure-container-registry", "aks-staging"],
        "annotations": {
            "summary": (
                "Multiple staging CI pipelines are failing at the 'docker push' "
                "step with HTTP 429 from Azure Container Registry. The ACR "
                "Basic-tier throttle (10 pulls/push per second) is being exceeded "
                "by concurrent builds."
            ),
            "description": (
                "Error: 'received unexpected HTTP status: 429 Too Many Requests' "
                "from registry contoso.azurecr.io. "
                "Concurrent pipeline count at time of alert: 14 (normal: 4). "
                "Root trigger: nightly dependency update PR bot opened 12 PRs "
                "simultaneously, each triggering a full build+push. "
                "ACR tier: Basic (throttled). Standard tier would not throttle. "
                "Affected repos: api-gateway, auth-svc, notification-svc, "
                "scheduler, 10 others."
            ),
            "pipeline_id": "multi-repo-staging-ci",
            "build_id": "20260514.70",
            "branch": "refs/heads/deps/auto-update-20260514",
            "repo": "contoso/platform",
            "stage": "Docker-Push",
            "error_code": "ACR_429_THROTTLED",
        },
    },

    # ── P3 ────────────────────────────────────────────────────────────────────
    {
        "incident_id": "INC-AZ-006",
        "title": "ado-pipeline: P3 – Code coverage gate blocking non-critical service PR",
        "severity_hint": "P3",
        "affected_services": ["reporting-svc-ci", "coverage-gate"],
        "annotations": {
            "summary": (
                "The 'reporting-svc' CI pipeline is blocking a PR merge because "
                "line coverage dropped from 82% to 74% after adding a new "
                "CSV export feature. The gate threshold is 80%."
            ),
            "description": (
                "Coverage gate: FAILED (74% < 80% threshold). "
                "Delta: -8% introduced by PR #389 (add CSV export endpoint). "
                "New code in CsvExportService.cs has 0 unit tests. "
                "No customer impact. PR author is on PTO. "
                "Reporting service is internal only; no SLA. "
                "Options: waive gate for this PR, add tests, or lower threshold."
            ),
            "pipeline_id": "reporting-svc-ci",
            "build_id": "20260514.19",
            "branch": "refs/heads/feature/csv-export",
            "repo": "contoso/reporting-service",
            "stage": "Coverage-Gate",
            "error_code": "COVERAGE_BELOW_THRESHOLD",
        },
    },
    {
        "incident_id": "INC-AZ-007",
        "title": "ado-pipeline: P3 – SAST scan found medium-severity secrets in build log",
        "severity_hint": "P3",
        "affected_services": ["security-scan-pipeline", "secrets-management"],
        "annotations": {
            "summary": (
                "The SAST step in 'platform-ci' detected a hardcoded connection "
                "string in a build log artifact. The string matches an Azure "
                "Storage SAS token pattern. The pipeline was halted."
            ),
            "description": (
                "Tool: Microsoft Security DevOps (MSDO) with Credential Scanner. "
                "Finding: CredScan HIGH – potential SAS token in "
                "build_output/publish_logs/step12.txt line 847. "
                "Token format: ?sv=2021-08-06&ss=bfqt&srt=... "
                "Likely source: verbose logging in StorageUploadTask.cs. "
                "Token expiry: 2026-06-01 (not yet expired – rotation needed). "
                "No evidence of external exposure yet."
            ),
            "pipeline_id": "platform-ci",
            "build_id": "20260514.44",
            "branch": "refs/heads/main",
            "repo": "contoso/platform",
            "stage": "SAST-Scan",
            "error_code": "CREDSCAN_SECRET_DETECTED",
        },
    },

    # ── P4 ────────────────────────────────────────────────────────────────────
    {
        "incident_id": "INC-AZ-008",
        "title": "ado-pipeline: P4 – Non-critical scheduled pipeline skipped due to branch policy",
        "severity_hint": "P4",
        "affected_services": ["nightly-report-pipeline"],
        "annotations": {
            "summary": (
                "The nightly scheduled run of 'data-export-nightly' was skipped "
                "because the target branch had no new commits since the last "
                "successful run. This is expected behaviour but triggered an alert."
            ),
            "description": (
                "Pipeline trigger: scheduled (02:00 UTC). "
                "Skip reason: 'Batch changes' policy — no new commits on "
                "refs/heads/main since last green run (2026-05-13T02:00Z). "
                "No action required. Alert threshold should be adjusted to "
                "suppress this non-actionable notification."
            ),
            "pipeline_id": "data-export-nightly",
            "build_id": "20260514.01",
            "branch": "refs/heads/main",
            "repo": "contoso/data-platform",
            "stage": "Scheduled-Trigger",
            "error_code": "PIPELINE_SKIPPED_NO_CHANGES",
        },
    },
]


def get_incident(incident_id: str) -> dict:
    """Return a single incident by ID, or raise KeyError."""
    for inc in INCIDENTS:
        if inc["incident_id"] == incident_id:
            return inc
    raise KeyError(f"No incident with id={incident_id!r}")


def get_incidents_by_severity(severity: str) -> list[dict]:
    """Return all incidents matching a severity hint (P1/P2/P3/P4)."""
    return [i for i in INCIDENTS if i["severity_hint"] == severity]


if __name__ == "__main__":
    print(f"Loaded {len(INCIDENTS)} fake Azure DevOps incidents\n")
    for inc in INCIDENTS:
        print(f"  {inc['incident_id']}  [{inc['severity_hint']}]  {inc['title'][:72]}")
