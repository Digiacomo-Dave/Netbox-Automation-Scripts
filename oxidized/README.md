# Oxidized NetBox Integration

This script generates the Oxidized `router.db` inventory using device information stored in NetBox.

## What It Does

The script:

- Queries NetBox for device roles enabled for Oxidized
- Retrieves active devices with a primary IPv4 address
- Determines the appropriate Oxidized model based on the NetBox platform
- Generates the Oxidized `router.db` file
- Sorts the device list alphabetically
- Triggers an Oxidized reload after updating the inventory

## Supported Platforms

The script currently maps NetBox platforms to the following Oxidized models:

- Cisco IOS → `ios`
- Cisco IOS-XE → `iosxe`
- Cisco NX-OS / Nexus → `nxos`
- Citrix NetScaler → `netscaler`

## Output Format

The generated `router.db` uses the following format:

    hostname:ip_address:model:group:site

Example:

    switch01:192.0.2.10:ios:access-switch:example-site

## Requirements

Python modules:

    requests
    ipaddress

The script also requires access to:

- NetBox REST API
- NetBox API token
- NetBox CA certificate
- Oxidized reload endpoint

## Configuration

Before using the script, update the following values appropriately for your environment:

    NETBOX_URL = "https://netbox.domain.com"
    NETBOX_TOKEN = "INSERT TOKEN HERE"

Also update the Oxidized reload URL near the bottom of the script.

## Security

Do not commit production API tokens, credentials, internal URLs, certificates, or other sensitive information to this repository.
