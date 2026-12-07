#!/usr/bin/env bash

set -Eeuo pipefail

NAMESPACE="kotsadm"
RESTORE_ROOT="/home/USERNAME"

DATA_FILE="${RESTORE_ROOT}/netbox-data.tar.gz"
DATABASE_FILE="${RESTORE_ROOT}/netbox-enterprise.pgsql"
SECRETS_FILE="${RESTORE_ROOT}/netbox-enterprise-secrets.yaml"
RESTORE_LOG="${RESTORE_ROOT}/netbox-enterprise-restore.log"


restore_media() {

    echo "======================================"
    echo " NetBox Media/Scripts/Reports Restore"
    echo "======================================"
    echo

    # --------------------------------------------------------
    # Verify Restore File
    # --------------------------------------------------------

    if [[ ! -f "${DATA_FILE}" ]]; then
        echo "ERROR: Restore file not found:"
        echo "  ${DATA_FILE}"
        return 1
    fi

    echo "Restore file found:"
    ls -lh "${DATA_FILE}"
    echo


    # --------------------------------------------------------
    # REQUIRE Maintenance Mode
    # --------------------------------------------------------

    echo "Checking NetBox maintenance mode..."

    NETBOX_MAINTENANCE_POD="$(kubectl get pod \
      -o name \
      -n "${NAMESPACE}" \
      -l 'maintenance-mode=true' \
      | head -n 1)"

    if [[ -z "${NETBOX_MAINTENANCE_POD}" ]]; then
        echo
        echo "======================================"
        echo " RESTORE ABORTED"
        echo "======================================"
        echo
        echo "NetBox Enterprise is NOT in maintenance mode."
        echo
        echo "Enable maintenance mode before attempting a restore."
        echo
        return 1
    fi

    echo
    echo "Maintenance mode confirmed."
    echo "Maintenance Pod: ${NETBOX_MAINTENANCE_POD}"
    echo


    # --------------------------------------------------------
    # Restore
    # --------------------------------------------------------

    echo "Restoring NetBox data..."
    echo

    cat "${DATA_FILE}" | kubectl exec "${NETBOX_MAINTENANCE_POD}" \
      -n "${NAMESPACE}" \
      -i \
      -- tar -xvzf - \
        --exclude=.velero \
        --exclude=reports/__init__.py \
        --no-same-owner \
        --no-same-permission \
        -C /opt/netbox/netbox

    echo
    echo "======================================"
    echo " NetBox Data Restore Complete"
    echo "======================================"
}


restore_secrets() {

    echo "======================================"
    echo " NetBox Enterprise Secrets Restore"
    echo "======================================"
    echo

    # --------------------------------------------------------
    # Verify Secrets File
    # --------------------------------------------------------

    if [[ ! -f "${SECRETS_FILE}" ]]; then
        echo "ERROR: Secrets file not found:"
        echo "  ${SECRETS_FILE}"
        return 1
    fi

    echo "Secrets file found:"
    ls -lh "${SECRETS_FILE}"
    echo

    # --------------------------------------------------------
    # Determine NetBox Enterprise Cluster Name
    # --------------------------------------------------------

    NETBOX_CLUSTER="$(kubectl get netboxenterprise \
      -n "${NAMESPACE}" \
      -ojsonpath='{.items[0].metadata.name}')"

    if [[ -z "${NETBOX_CLUSTER}" ]]; then
        echo "ERROR: Unable to determine NetBox Enterprise cluster name."
        return 1
    fi

    echo "NetBox Enterprise Cluster: ${NETBOX_CLUSTER}"
    echo

    # --------------------------------------------------------
    # Restore Secrets
    # --------------------------------------------------------

    echo "Restoring NetBox Enterprise secrets..."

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
        kubectl create \
          --dry-run=client \
          --filename "${SECRETS_FILE}" \
          -o go-template="{{ if eq .metadata.name \"${NETBOX_CLUSTER}-${SECRET}\" }}${SECRET_TEMPLATE}{{ end }}"
    done \
    | kubectl apply \
        --server-side \
        --force-conflicts \
        --namespace "${NAMESPACE}" \
        --filename -

    echo
    echo "======================================"
    echo " Secrets Restore Complete"
    echo "======================================"
}



restore_database() {

    echo "======================================"
    echo " NetBox Enterprise Database Restore"
    echo "======================================"
    echo

    # --------------------------------------------------------
    # Verify Database Dump
    # --------------------------------------------------------

    if [[ ! -f "${DATABASE_FILE}" ]]; then
        echo "ERROR: Database dump not found:"
        echo "  ${DATABASE_FILE}"
        return 1
    fi

    echo "Database dump found:"
    ls -lh "${DATABASE_FILE}"
    echo

    echo "Checking database dump integrity..."

    if ! grep -q '^-- PostgreSQL database cluster dump complete$' \
        "${DATABASE_FILE}"; then

        echo
        echo "======================================"
        echo " RESTORE ABORTED"
        echo "======================================"
        echo
        echo "Database dump is incomplete."
        echo "Nothing was restored."
        return 1
    fi

    echo "Database dump appears complete."
    echo


    # --------------------------------------------------------
    # REQUIRE Maintenance Mode
    # --------------------------------------------------------

    echo "Checking NetBox maintenance mode..."

    NETBOX_MAINTENANCE_POD="$(kubectl get pod \
      -o name \
      -n "${NAMESPACE}" \
      -l 'maintenance-mode=true' \
      | head -n 1)"

    if [[ -z "${NETBOX_MAINTENANCE_POD}" ]]; then

        echo
        echo "======================================"
        echo " RESTORE ABORTED"
        echo "======================================"
        echo
        echo "NetBox Enterprise is NOT in maintenance mode."
        echo
        echo "Enable maintenance mode before restoring the database."
        return 1
    fi

    echo "Maintenance mode confirmed."
    echo


    # --------------------------------------------------------
    # Locate PostgreSQL
    # --------------------------------------------------------

    POSTGRESQL_MAIN_POD="$(kubectl get pod \
      -o name \
      -n "${NAMESPACE}" \
      -l 'postgres-operator.crunchydata.com/role=master' \
      | head -n 1)"

    if [[ -z "${POSTGRESQL_MAIN_POD}" ]]; then
        echo "ERROR: PostgreSQL primary pod not found."
        return 1
    fi

    echo "PostgreSQL Pod: ${POSTGRESQL_MAIN_POD}"
    echo


    # --------------------------------------------------------
    # Determine Optional Components
    # --------------------------------------------------------

    DIODE_DEPLOYMENT_COUNT="$(
        kubectl get deployments \
          -n "${NAMESPACE}" \
          -o name | grep -c diode || :
    )"

    HYDRA_DEPLOYMENT_COUNT="$(
        kubectl get deployments \
          -n "${NAMESPACE}" \
          -o name | grep -c hydra || :
    )"


    # --------------------------------------------------------
    # FINAL WARNING
    # --------------------------------------------------------

    echo "WARNING:"
    echo
    echo "The existing NetBox databases are about to be DROPPED"
    echo "and replaced with:"
    echo
    echo "  ${DATABASE_FILE}"
    echo

    read -r -p "Type RESTORE to continue: " CONFIRM

    if [[ "${CONFIRM}" != "RESTORE" ]]; then
        echo
        echo "Database restore cancelled."
        return 1
    fi

    echo


    # --------------------------------------------------------
    # Drop Existing Databases
    # --------------------------------------------------------

    echo "Dropping existing databases..."

    for DB in netbox diode hydra copilot; do

        kubectl exec "${POSTGRESQL_MAIN_POD}" \
          -n "${NAMESPACE}" \
          -c database \
          -- dropdb --if-exists --force "${DB}"

    done

    for DB in platform_auth platform_auth_fga; do

        if grep -q "^\\\\connect ${DB}\$" "${DATABASE_FILE}"; then

            kubectl exec "${POSTGRESQL_MAIN_POD}" \
              -n "${NAMESPACE}" \
              -c database \
              -- dropdb --if-exists --force "${DB}"

        fi

    done

    echo


    # --------------------------------------------------------
    # Recreate Databases
    # --------------------------------------------------------

    echo "Creating databases..."

    (
        if [[ "${DIODE_DEPLOYMENT_COUNT}" -gt 0 ]]; then
            echo "CREATE DATABASE diode WITH TEMPLATE = template0 ENCODING = 'UTF8';"
        fi

        if [[ "${HYDRA_DEPLOYMENT_COUNT}" -gt 0 ]]; then
            echo "CREATE DATABASE hydra WITH TEMPLATE = template0 ENCODING = 'UTF8';"
        fi

        if grep -q '^\\connect copilot$' "${DATABASE_FILE}"; then
            echo "CREATE DATABASE copilot WITH TEMPLATE = template0 ENCODING = 'UTF8';"
        fi

        for DB in platform_auth platform_auth_fga; do

            if grep -q "^\\\\connect ${DB}\$" "${DATABASE_FILE}"; then
                echo "CREATE DATABASE ${DB} WITH TEMPLATE = template0 ENCODING = 'UTF8';"
            fi

        done

        echo "CREATE DATABASE netbox WITH TEMPLATE = template0 ENCODING = 'UTF8';"

    ) | kubectl exec "${POSTGRESQL_MAIN_POD}" \
          -n "${NAMESPACE}" \
          -i \
          -c database \
          -- psql -d template1 -f-



    # --------------------------------------------------------
    # Restore Database Dump
    # --------------------------------------------------------

    echo "Restoring database dump..."
    echo

    grep -v -E '^(ALTER|CREATE|DROP) (DATABASE|ROLE) ' \
        "${DATABASE_FILE}" \
    | kubectl exec "${POSTGRESQL_MAIN_POD}" \
        -n "${NAMESPACE}" \
        -i \
        -c database \
        -- psql -d netbox -f- 2>&1 \
    | tee "${RESTORE_LOG}"

    echo


    # --------------------------------------------------------
    # Check Restore Errors
    # --------------------------------------------------------

    ERROR_COUNT="$(grep -c 'ERROR:' "${RESTORE_LOG}" || true)"

    echo "======================================"
    echo " Database Restore Finished"
    echo "======================================"
    echo
    echo "PostgreSQL errors reported: ${ERROR_COUNT}"
    echo

    if [[ "${ERROR_COUNT}" -gt 0 ]]; then

        echo "WARNING: Database restore reported errors."
        echo
        echo "Review:"
        echo "  ${RESTORE_LOG}"
        echo
        echo "Keep NetBox in maintenance mode."
        return 1

    fi

    echo "Database restore completed without PostgreSQL errors."


    # --------------------------------------------------------
    # Restore Database Permissions
    # --------------------------------------------------------

    echo
    echo "Setting database permissions..."
    echo

    for DB in $(kubectl exec "${POSTGRESQL_MAIN_POD}" \
      -n "${NAMESPACE}" \
      -c database \
      -- \
        psql -t -c "SELECT datname FROM pg_database WHERE datname IN ('netbox', 'hydra', 'diode', 'copilot');"
    ); do

        echo "Setting permissions for database: ${DB}"

        kubectl exec "${POSTGRESQL_MAIN_POD}" \
          -n "${NAMESPACE}" \
          -i \
          -c database \
          -- \
            psql --dbname "${DB}" -e -c "\
              ALTER DATABASE ${DB} OWNER TO ${DB}; \
              GRANT ALL PRIVILEGES ON DATABASE ${DB} TO ${DB}; \
              GRANT CREATE ON SCHEMA public TO ${DB}; \
              GRANT ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA public TO ${DB}; \
              GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO ${DB}; \
              GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO ${DB}; \
            "

    done

    echo
    echo "Database permissions successfully restored."

}




COMMAND="${1:-}"

case "$COMMAND" in

    restore_media)
        restore_media
        ;;
    restore_secrets)
        restore_secrets
        ;;
    restore_database)
        restore_database
        ;;

    *)
        echo "NetBox Enterprise Restore Utility"
        echo
        echo "Usage:"
        echo "  $0 restore_media"
        echo "  $0 restore_secrets"
        echo "  $0 restore_database"
        echo
        exit 1
        ;;
esac
