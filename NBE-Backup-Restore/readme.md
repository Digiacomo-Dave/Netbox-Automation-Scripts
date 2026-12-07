# NetBox Enterprise Backup & Restore

Bash scripts for manually backing up and restoring a NetBox Enterprise deployment.

These scripts simplify the standard NetBox Enterprise backup and restore procedures by providing commands for backing up and restoring the major components individually.

## NetBox Documentation

Official NetBox Enterprise backup documentation:

https://netboxlabs.com/docs/enterprise/nbe-backups/#media-scripts-and-reports-1

## Backup Components

A complete backup consists of three components:

1. **Cluster Secrets**
   - Passwords
   - API tokens
   - SSH keys
   - Certificates
   - Other Kubernetes secrets

2. **Media, Scripts and Reports**
   - Uploaded images and media
   - Custom scripts
   - Reports

3. **PostgreSQL Database**
   - Sites
   - Devices
   - IPAM data
   - Configuration and other NetBox database content

## Files

```text
nbe-backup.sh
nbe-restore.sh
```

### nbe-backup.sh

Creates the individual NetBox Enterprise backup files and can transfer the completed backup to another server.

### nbe-restore.sh

Restores the individual NetBox Enterprise backup components.

The NetBox Enterprise instance must be in **Maintenance Mode** before performing a restore.

---

# Backup Process

## 1. Become root

```bash
sudo su -
```

## 2. Enter the NetBox Enterprise Kubernetes shell

```bash
sudo /var/lib/embedded-cluster/bin/netbox-enterprise shell
```

## 3. Back up Cluster Secrets

```bash
./nbe-backup.sh backup_secrets
```

Creates:

```text
netbox-enterprise-secrets.yaml
```

## 4. Back up Media, Scripts and Reports

```bash
./nbe-backup.sh backup_media
```

Creates:

```text
netbox-data.tar.gz
```

## 5. Back up the PostgreSQL Database

```bash
./nbe-backup.sh backup_database
```

Creates:

```text
netbox-enterprise.pgsql
```

## 6. Verify the backup files

The backup files are stored in:

```text
/opt/netbox-backups
```

Verify them with:

```bash
ls -l /opt/netbox-backups
```

A complete backup should contain:

```text
netbox-enterprise-secrets.yaml
netbox-data.tar.gz
netbox-enterprise.pgsql
```

## 7. Transfer the Backup

The backup script can transfer the completed files to the destination server:

```bash
./nbe-backup.sh transfer
```

The destination server and account are configured inside `nbe-backup.sh`.

Existing backup files at the destination may need to be removed before transferring a new backup.

---

# Restore Process

> **IMPORTANT:** The destination NetBox Enterprise instance must be placed into Maintenance Mode before beginning a restore.

## 1. Enable Maintenance Mode

Using the NetBox Enterprise Admin Console:

1. Open **Config**.
2. Select **Enable maintenance mode**.
3. Check **Enable maintenance mode**.
4. Click **Save Config**.
5. Apply/deploy the configuration change.
6. Verify that NetBox Enterprise is running in Maintenance Mode.

## 2. Become root

```bash
sudo su -
```

## 3. Enter the NetBox Enterprise Kubernetes shell

```bash
sudo /var/lib/embedded-cluster/bin/netbox-enterprise shell
```

## 4. Restore Cluster Secrets

```bash
./nbe-restore.sh restore_secrets
```

Uses:

```text
netbox-enterprise-secrets.yaml
```

## 5. Restore Media, Scripts and Reports

```bash
./nbe-restore.sh restore_media
```

Uses:

```text
netbox-data.tar.gz
```

## 6. Restore the PostgreSQL Database

```bash
./nbe-restore.sh restore_database
```

Uses:

```text
netbox-enterprise.pgsql
```

## 7. Disable Maintenance Mode

After the restore has completed successfully:

1. Return to the NetBox Enterprise Admin Console.
2. Open **Config**.
3. Disable **Enable maintenance mode**.
4. Save the configuration.
5. Deploy the configuration change.
6. Verify normal NetBox operation.

---

# Quick Reference

## Backup

```bash
sudo su -
sudo /var/lib/embedded-cluster/bin/netbox-enterprise shell

./nbe-backup.sh backup_secrets
./nbe-backup.sh backup_media
./nbe-backup.sh backup_database
./nbe-backup.sh transfer
```

## Restore

Enable **Maintenance Mode** first.

```bash
sudo su -
sudo /var/lib/embedded-cluster/bin/netbox-enterprise shell

./nbe-restore.sh restore_secrets
./nbe-restore.sh restore_media
./nbe-restore.sh restore_database
```

Then disable **Maintenance Mode** after verifying the restore.

---

# Security

These scripts create backup files containing highly sensitive NetBox Enterprise data.

**Never commit generated backup files to this repository.**

In particular, do not commit:

```text
netbox-enterprise-secrets.yaml
netbox-enterprise.pgsql
netbox-data.tar.gz
```

The Cluster Secrets backup may contain passwords, API tokens, SSH keys, certificates, and other credentials.

Only the sanitized backup and restore scripts should be stored in this repository.
