# NetBox Automation Scripts

A collection of Python scripts, backup and restore utilities,
and Oxidized integrations developed to automate, maintain,
and manage NetBox environments.

These tools were created to simplify routine network management
tasks, reduce repetitive manual work, and improve operational
efficiency.

## Repository Structure

| Folder | Description |
| :--- | :--- |
| `Custom Scripts/` | Custom Python scripts designed to run directly within the NetBox UI for network automation, data validation, bulk updates, and operational tasks. |
| `NBE-Backup-Restore/` | Bash utilities and procedures for backing up and restoring NetBox Enterprise (NBE) environments. |
| `oxidized/` | Configuration and integration scripts for managing network device configuration backups using Oxidized and NetBox. |

## Overview

### Custom Scripts

Contains Python scripts designed to execute within the
NetBox environment.

These scripts extend NetBox functionality by automating
common network management and administrative tasks.

### NetBox Enterprise Backup and Restore

Contains utilities developed to simplify the backup and
restoration of NetBox Enterprise environments.

These scripts help automate backup operations and provide
a structured approach to restoring NetBox data.

### Oxidized Integration

Contains scripts and configuration examples for integrating
Oxidized with NetBox.

This integration allows NetBox to serve as a source of truth
for network device inventory used by Oxidized.

## Prerequisites

Depending on the script or integration, requirements may include:

- Python 3
- NetBox or NetBox Enterprise
- NetBox API connectivity
- NetBox API token with appropriate permissions
- Oxidized
- Bash and standard Linux utilities
- Additional Python dependencies

Review individual scripts for specific requirements.

## Getting Started

### 1. Clone the Repository

```bash
git clone <YOUR_REPOSITORY_URL>
cd Netbox-Automation-Scripts
```

### 2. Select the Appropriate Directory

Navigate to the directory containing the automation
tools you want to use.

- `Custom Scripts/`
- `NBE-Backup-Restore/`
- `oxidized/`

### 3. Review Script Configuration

Before executing any script:

1. Review the script and its intended functionality.
2. Update environment-specific configuration values.
3. Configure authentication using the method supported
   by the individual script.
4. Verify connectivity to the required systems.
5. Test the script before using it in production.

## Security Considerations

These scripts are intended to be reusable across different
network environments.

Before deploying or modifying any script:

- Never commit production passwords or API tokens.
- Remove internal hostnames and company-specific information.
- Avoid publishing sensitive network addressing information.
- Use appropriate authentication and credential management.
- Review configuration files before committing changes.
- Test backup and restore procedures in a non-production
  environment whenever possible.

## Disclaimer

These scripts are provided as examples of network automation
and operational utilities.

They should be reviewed, tested, and adapted to meet the
requirements of your individual environment.

Always validate configuration changes and backup/restore
procedures before executing them against production systems.

## Purpose

The goal of this repository is to maintain a collection of
reusable tools that simplify NetBox administration, improve
network automation workflows, and reduce repetitive
manual tasks.
