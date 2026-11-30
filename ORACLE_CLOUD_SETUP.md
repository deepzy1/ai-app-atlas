# Oracle Cloud Always Free setup and required handoff

No Oracle resources have been created by this phase. OCI CLI/account credentials,
VM SSH access and domain/DNS access are not configured in this workspace. Existing
tenancy usage and billing status therefore remain **unverified**. Do not send
private keys, passwords or API signing keys in chat.

## Cost boundary and allocation

Requested architecture: one `VM.Standard.A1.Flex`, Ubuntu ARM64 LTS, at most
2 OCPUs / 12 GB RAM, and one default-size 50 GB boot volume, subject to **remaining**
tenancy allowance. These are a proposed allocation, not provisioned resources.
Reuse an existing suitable free VM when available. Do not automatically upgrade
the account, request a paid replacement, or create a load balancer/managed database.

Oracle's current documentation specifies a tenancy-wide free A1 allowance of
1,500 OCPU-hours and 9,000 GB-hours per month, equivalent to 2 OCPUs / 12 GB.
The combined boot/block allowance is 200 GB in the home region, shared across
resources, not an additional allocation for this app. Check all current usage.
Always Free idle VMs can be reclaimed; keep independent backups.
[Oracle Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)

Possible costs include exceeding compute/storage/backup/network allowances, using
another region, choosing a paid shape or marketplace image, or purchasing a domain.
Trial credit eligibility alone is not Always Free eligibility. Service quota is
capacity permission, not a guarantee that usage is free. Budgets alert after usage;
they are not hard spending caps. Stop at any nonzero/unexplained estimate or missing
eligibility label. This workflow never authorizes paid resources.

## 1. You: check the existing account before creating anything

1. Sign in to your existing OCI Console and select the tenancy's **home region**.
2. Under **Governance & Administration → Limits, Quotas and Usage**, select Compute.
   Check A1 core and memory limits/usage at both availability-domain and regional
   scope, all compartments, and any active compartment quotas. Record the remaining
   allocation. Check Storage usage, including existing/detached boot volumes,
   block volumes and backups throughout the home region.
3. In **Billing & Cost Management**, review current subscription/trial status,
   cost analysis and existing resources. Do not click Upgrade. Check any network
   or backup option's current eligibility. An existing paid resource cannot be
   ruled out by this workspace's local tests.
4. Decide whether a suitable existing free VM can host Atlas. Otherwise open
   **Compute → Instances → Create instance** and review settings below, without
   submitting until eligibility and remaining allowance are confirmed.

Optional read-only CLI inventory, in Oracle Cloud Shell or an already configured
local OCI CLI session:

```bash
export TENANCY_OCID='ocid1.tenancy...'
export COMPARTMENT_OCID='ocid1.compartment...'
export OCI_REGION='your-home-region'
export OCI_AD='your-full-availability-domain-name'
bash scripts/oci-preflight.sh
```

The script queries limits, availability and resources; it has no creation commands.
Its resource lists cover the supplied compartment/AD. Repeat listings for every
relevant compartment and AD; do not treat an incomplete inventory as a clean bill.
If any API fails, resolve access or use the Console; do not skip the check.
[Oracle tenancy limit checks](https://docs.oracle.com/en-us/iaas/Content/General/service-limits/view-tenancy.htm)

## 2. You: choose only eligible instance settings

- Image: Ubuntu 24.04 LTS ARM64 platform image explicitly eligible for Always Free.
  Avoid marketplace licensing charges. Confirm eligibility in your Console.
- Shape: `VM.Standard.A1.Flex`; **maximum new allocation** is the lesser of
  2 OCPUs / 12 GB and the tenancy's remaining free capacity. If you have already
  used the allowance, use the existing VM or stop. Do not select A2/A4/E shapes as
  automatic substitutes. Out-of-capacity means wait or try another eligible AD
  in the home region; never silently choose a paid alternative.
- Boot disk: default 50 GB within the remaining combined free storage. Do not
  enable premium performance or automatic extra backups without verifying cost.
- Network: existing suitable VCN/public subnet or a minimal VCN, internet gateway
  and public route. No NAT gateway, load balancer or other paid convenience service.
- SSH: upload your **public** key. Keep the private key locally, mode 600. Use the
  `ubuntu` user. Do not enable password access just to simplify deployment.
- Before clicking Create: confirm the Console's Always Free eligibility labels,
  total resulting usage, cost estimate and all optional choices. Save a screenshot
  or record of the review without credentials. Stop if the estimate is unclear.

## 3. Network and SSH

OCI security list/NSG ingress: TCP 22 from your administrator public IP `/32`;
TCP 80/443 from public clients (`0.0.0.0/0`, and `::/0` only if configuring IPv6).
Keep 8000/8008 closed. Preserve necessary outbound DNS, package/HTTPS and optional
SMTP access. Update the SSH source rule if your administrator IP changes.

Ubuntu host firewall rules must also allow 22/80/443. Inspect the image's existing
firewall with `sudo iptables -S` and `sudo ufw status` before changing it; OCI Ubuntu
images may include rules beyond UFW. Add web rules before a final REJECT if needed,
preserve SSH, and never flush the firewall blindly. Use OCI console access for
recovery. Docker-published ports can bypass UFW, so production explicitly binds
the application to loopback. [Docker firewall caveat](https://docs.docker.com/engine/install/ubuntu/#firewall-limitations)

Verify from your machine:

```bash
chmod 600 /path/to/ssh-key
ssh -i /path/to/ssh-key ubuntu@VM_PUBLIC_IP
uname -m
```

Expected architecture: `aarch64`. Then follow `DEPLOYMENT.md` for source transfer,
data migration, the explicit production volume, Nginx, certificates and verification.

## 4. Domain and completion handoff

No purchased domain is assumed. Choose a hostname you control, or separately decide
whether to obtain one. Add its A record to the VM IPv4; request certificates only
after DNS is reachable. Public HTTPS and automatic renewal remain pending until
these external actions are completed. A local self-signed test is not a public certificate.

To continue deployment, provide only: home region, reviewed remaining free A1/storage
allocation, chosen existing/new VM and public IP, SSH username/key **path** (or run
the documented commands yourself), and chosen hostname/DNS status. Use a supported
secure account session for credentials; never paste key material here.

After deployment, record the actual shape/OCPU/RAM/volume allocation, instance OCID,
public HTTPS URL, certificate expiry/renewal result, VM reboot result, and a fresh
Console resource/billing review. Until then Phase 2.4 is not complete.
