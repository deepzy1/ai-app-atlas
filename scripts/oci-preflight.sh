#!/usr/bin/env bash
# Read-only account/limit inventory. This script never launches or upgrades anything.
set -euo pipefail
: "${TENANCY_OCID:?Set tenancy OCID}"
: "${COMPARTMENT_OCID:?Set target compartment OCID}"
: "${OCI_REGION:?Set home region}"
: "${OCI_AD:?Set chosen availability-domain name}"
command -v oci >/dev/null || { echo 'Configure OCI CLI locally or use Oracle Cloud Shell.' >&2; exit 1; }
oci iam tenancy get --tenancy-id "$TENANCY_OCID" --region "$OCI_REGION"
oci limits value list --compartment-id "$TENANCY_OCID" --service-name compute --all --region "$OCI_REGION"
for limit in standard-a1-core-count standard-a1-memory-count; do
  oci limits resource-availability get --compartment-id "$TENANCY_OCID" \
    --service-name compute --limit-name "$limit" --availability-domain "$OCI_AD" --region "$OCI_REGION"
done
oci compute instance list --compartment-id "$COMPARTMENT_OCID" --all --region "$OCI_REGION"
oci bv boot-volume list --compartment-id "$COMPARTMENT_OCID" --availability-domain "$OCI_AD" --all --region "$OCI_REGION"
oci bv volume list --compartment-id "$COMPARTMENT_OCID" --all --region "$OCI_REGION"
echo 'READ-ONLY inventory complete. Check every compartment/AD and the Console billing eligibility before provisioning.'
