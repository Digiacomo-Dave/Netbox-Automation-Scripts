#!/usr/bin/env bash

set -Eeuo pipefail

BACKUP_DIR="/opt/netbox-backups"
NAMESPACE="kotsadm"

# Remote Server Host,Login and Home Directory
REMOTE_USER="USERNAME"
REMOTE_HOST="IP OR HOSTNAME"
REMOTE_DIR="/home/USERNAME"


backup_secrets() {


    echo "======================================"
    echo " NetBox Enterprise Secrets Backup"
    echo "======================================"
    echo

    echo "Cleaning previous backup files..."

    find "${BACKUP_DIR}" \
      -mindepth 1 \
      -maxdepth 1 \
      -type f \
      -delete

    echo "Backup directory cleaned."
    echo

    # --------------------------------------------------------
    # Determine NetBox Enterprise Cluster
    # --------------------------------------------------------

    NETBOX_CLUSTER="$(kubectl get netboxenterprise \
      -n "${NAMESPACE}" \
      -ojsonpath='{.items[0].metadata.name}')"

    if [[ -z "${NETBOX_CLUSTER}" ]]; then
        echo "ERROR: Unable to determine NetBox Enterprise cluster."
        return 1
    fi

    echo "NetBox Enterprise Cluster: ${NETBOX_CLUSTER}"
    echo


    # --------------------------------------------------------
    # Backup Secrets
    # --------------------------------------------------------

    SECRETS_FILE="${BACKUP_DIR}/netbox-enterprise-secrets.yaml"

    SECRET_TEMPLATE='---
apiVersion: v1
kind: Secret
metadata:
  name: {{ .metadata.name }}
  labels:
{{- range $key, $value := .metadata.labels }}
    {{ $key }}: "{{ $value }}"
{{- end }}
type: {{ .type }}
data:
{{- range $key, $value := .data }}
  {{ $key }}: "{{ $value }}"
{{- end }}
'

    # Create/empty the secrets file
    : > "${SECRETS_FILE}"

    # Protect it
    chmod 600 "${SECRETS_FILE}"

    echo "Backing up NetBox Enterprise secrets..."

    for SECRET in \
        netbox-config \
        netbox-superuser \
        diode-hydra-secret \
        diode-auth-oauth2-secret \
        keycloak-admin \
        keycloak-operator \
        keycloak-pas \
        pas-secrets
    do

        kubectl get secret "${NETBOX_CLUSTER}-${SECRET}" \
          --namespace "${NAMESPACE}" \
          --ignore-not-found \
          -o go-template="${SECRET_TEMPLATE}"

    done >> "${SECRETS_FILE}"

    echo
    echo "Secrets backup complete:"
    ls -lh "${SECRETS_FILE}"
    echo
}






backup_media() {

    # --------------------------------------------------------
    # Media, Scripts, Reports, and Static Files
    # --------------------------------------------------------

    NETBOX_MAIN_POD="$(kubectl get pod \
      -o name \
      -n "${NAMESPACE}" \
      -l 'app.kubernetes.io/component=netbox' \
      | head -n 1)"

    echo "NetBox Pod: ${NETBOX_MAIN_POD}"
    echo
    echo "Creating netbox-data.tar.gz..."

    kubectl exec "${NETBOX_MAIN_POD}" \
      -n "${NAMESPACE}" \
      -c netbox \
      -- /bin/sh -c ' \
          cd /opt/netbox/netbox && \
          find media scripts reports static -type f -not -path "*/.velero/*" > /tmp/files.txt && \
          tar -czf - \
          --owner=0 \
          --group=0 \
          -T /tmp/files.txt' \
      > "${BACKUP_DIR}/netbox-data.tar.gz"

    echo
    echo "Backup complete:"
    ls -lh "${BACKUP_DIR}/netbox-data.tar.gz"
}





backup_database() {

    echo "======================================"
    echo " NetBox Enterprise Database Dump"
    echo "======================================"

    echo
    echo "Backup directory: ${BACKUP_DIR}"
    echo

    NETBOX_DATABASE_FILE="${BACKUP_DIR}/netbox-enterprise.pgsql"

    POSTGRESQL_MAIN_POD="$(kubectl get pod \
      -o name \
      -n "${NAMESPACE}" \
      -l 'postgres-operator.crunchydata.com/role=master' \
      | head -n 1)"

    EXCLUDE_DATABASES="$(kubectl exec "${POSTGRESQL_MAIN_POD}" \
      -n "${NAMESPACE}" \
      -c database \
      -- \
        psql -t -c "SELECT CONCAT('--exclude-database=', datname) \
          FROM pg_database \
          WHERE datname <> ALL ('{netbox,diode,hydra,copilot,platform_auth,platform_auth_fga}')" \
    )"

    kubectl exec "${POSTGRESQL_MAIN_POD}" \
      -n "${NAMESPACE}" \
      -c database \
      -- \
        pg_dumpall \
          $(printf '%s\n' "${EXCLUDE_DATABASES}") \
      > "${NETBOX_DATABASE_FILE}"

    echo "  Complete: ${NETBOX_DATABASE_FILE}"
    echo

}

transfer() {

    echo "======================================"
    echo " NetBox Enterprise File Transfer to NB DEV Server"
    echo "======================================"



    scp "${BACKUP_DIR}/netbox-data.tar.gz" \
        "${REMOTE_USER}@${REMOTE_HOST}:${REMOTE_DIR}/"

    scp "${BACKUP_DIR}/netbox-enterprise.pgsql" \
        "${REMOTE_USER}@${REMOTE_HOST}:${REMOTE_DIR}/"


    scp "${BACKUP_DIR}/netbox-enterprise-secrets.yaml" \
        "${REMOTE_USER}@${REMOTE_HOST}:${REMOTE_DIR}/"



}


# ------------------------------------------------------------
# Main
# ------------------------------------------------------------

COMMAND="${1:-}"

case "$COMMAND" in


    backup_secrets)
        backup_secrets
        ;;
    backup_media)
        backup_media
        ;;
    backup_database)
        backup_database
        ;;
    transfer)
        transfer
        ;;


    *)
        echo "NetBox Enterprise Backup Utility"
        echo
        echo "Usage:"
        echo "  $0 backup_secrets"
        echo "  $0 backup_media"
        echo "  $0 backup_database"
        echo "  $0 transfer"
        echo
        exit 1
        ;;

esac
