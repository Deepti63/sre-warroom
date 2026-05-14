# Release Pipeline Failure Runbook

## Symptoms
- Release pipeline stuck waiting for agent
- Agent pool offline or at capacity
- AKS deploy stage blocked

## Diagnosis

```bash
# List agents in the pool
az devops agent list --pool-id <pool-id> --org https://dev.azure.com/contoso

# Check Azure VM quota
az vm list-usage --location eastus --output table

# Check AKS pod status
kubectl get pods -n prod -l app=<service>
```

## Remediation

### Agent Pool Exhausted
1. Identify offline VMs: Azure Portal → VM Scale Set → Instances
2. Request quota increase or deallocate idle VMs in dev
3. Manually scale the agent VMSS:
   ```
   az vmss scale --resource-group rg-agents --name prod-linux-vmss --new-capacity 5
   ```
4. Re-queue blocked pipeline runs

### AKS ImagePullBackOff
1. Check image tag exists in ACR:
   ```
   az acr repository show-tags --name contoso --repository <image-name>
   ```
2. If image missing, re-trigger the build pipeline
3. If credentials issue:
   ```
   kubectl create secret docker-registry acr-secret \
     --docker-server=contoso.azurecr.io \
     --docker-username=<sp-id> \
     --docker-password=<sp-secret> -n prod
   ```
