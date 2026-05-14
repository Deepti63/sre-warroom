# Generic Pipeline Failure Runbook

## Symptoms
- Pipeline stuck, timed out, or erroring at any stage
- Artifact publish/push blocked
- Downstream deployments queued

## Immediate Steps

1. **Check pipeline logs** in Azure DevOps → Pipelines → select run → expand failing stage
2. **Identify the failure stage** (Build / Test / Publish / Deploy)
3. **Check agent pool health**
   ```
   az devops agent list --pool-id <pool-id> --org https://dev.azure.com/<org>
   ```
4. **Retry the pipeline** if the failure appears transient (network, flaky test)
   ```
   az pipelines run --id <pipeline-id> --org https://dev.azure.com/<org>
   ```
5. **Check quota limits** if agents are offline
   ```
   az vm list-usage --location eastus --query "[?name.value=='cores']"
   ```
6. **Unlock stale Terraform state** if infra pipeline
   ```
   terraform force-unlock <lock-id>
   ```

## Escalation
- P1: Page on-call SRE immediately
- P2: Notify team lead, create incident ticket
- P3/P4: File a Jira ticket, monitor
