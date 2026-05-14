# Infrastructure Pipeline (Terraform) Runbook

## Symptoms
- `terraform apply` timeout
- Partial resource provisioning
- State file locked

## Diagnosis

```bash
# Check Terraform state lock
terraform show -json terraform.tfstate | jq .values.lock_info

# Check Azure ARM deployment status
az deployment group show \
  --resource-group rg-staging \
  --name mi-staging-$(date +%Y%m%d) \
  --query properties.provisioningState
```

## Remediation

### Stale Lock
```bash
terraform force-unlock <lock-id>
```

### Timed-Out ARM Deployment
1. Cancel the stuck deployment in Azure Portal → Resource Group → Deployments
2. Delete partially created resources if safe
3. Re-run `terraform plan` to verify desired state
4. Re-run `terraform apply -auto-approve`

### Quota Limits
```bash
az vm list-usage --location eastus --output table | grep -i sql
# Request quota increase via support ticket if needed
```
