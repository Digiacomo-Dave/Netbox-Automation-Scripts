#!/usr/bin/env python3

import requests
import ipaddress
import os
import pynetbox

script_dir = os.path.dirname(os.path.abspath(__file__))

NETBOX_URL = "https://netbox.example.com"
NETBOX_TOKEN = "INSERT TOKEN HERE"

CA_CERT = os.path.join(script_dir, "nbe-ca.crt")
OUTPUT_FILE = os.path.join(script_dir, "router.db")


headers = {
    "Authorization": f"Token {NETBOX_TOKEN}",
    "Accept": "application/json"
}


def get_model(platform_name):

    if not platform_name:
        return "ios"

    p = platform_name.upper()

    if "NXOS" in p:
        return "nxos"
    if "NX-OS" in p:
        return "nxos"
    if "NEXUS" in p:
        return "nxos"
    if "IOSXE" in p:
        return "iosxe"
    if "CAT9K" in p:
        return "ios"
    if "9800" in p:
        return "ios"
    if "ASR" in p:
        return "ios"
    if "CITRIX" in p:
        return "netscaler"
    return "ios"


def get_oxidized_roles():

    roles = set()

    url = f"{NETBOX_URL}/api/dcim/device-roles/"

    response = requests.get(
        url,
        headers=headers,
        verify=CA_CERT,
        timeout=60
    )

    response.raise_for_status()

    data = response.json()

    for role in data["results"]:

        if role["custom_fields"].get("oxidized") is True:
            roles.add(role["name"])

    return roles


def get_devices():

    url = (
        f"{NETBOX_URL}/api/dcim/devices/"
        f"?limit=1000"
        f"&exclude=config_context"
        f"&has_primary_ip=true"
        f"&role=access-switch"
        f"&role=bgp-router"
        f"&role=core-switch"
        f"&role=dmz-switch"
        f"&role=load-balancer"
        f"&role=wireless-controller"
    )

    while url:

        response = requests.get(
            url,
            headers=headers,
            verify=CA_CERT,
            timeout=60
        )

        response.raise_for_status()

        data = response.json()

        for device in data["results"]:
            yield device

        url = data["next"]


oxidized_roles = get_oxidized_roles()

print("\nOxidized Enabled Roles")
print("----------------------")

for role in sorted(oxidized_roles):
    print(role)

platforms = set()
lines = []

for device in get_devices():

    role = device.get("role")

    if not role:
        continue

    if role["name"] not in oxidized_roles:
        continue

    status = device.get("status", {})

    if status.get("value") != "active":
        continue


    primary_ip = device.get("primary_ip4")

    if not primary_ip:
        continue

    hostname = device["name"]

    ip_addr = str(
        ipaddress.ip_interface(
            primary_ip["address"]
        ).ip
    )

    platform = device.get("platform")

    platform_name = ""

    if platform:
        platform_name = platform.get("name", "")
        platforms.add(platform_name)

    model = get_model(platform_name)

    group = role["name"]

    site = device["site"]["slug"]

    line = (
        f"{hostname}:"
        f"{ip_addr}:"
        f"{model}:"
        f"{group}:"
        f"{site}"
    )

    lines.append(line)

lines.sort()

with open(OUTPUT_FILE, "w") as f:

    for line in lines:
        f.write(line + "\n")

print("\nUnique Platforms Found")
print("----------------------")

for platform in sorted(platforms):
    print(platform)

print(f"\nWrote {len(lines)} devices to {OUTPUT_FILE}")


print("Reloading Oxidized...")

requests.get(
    "http://oxidized.example.com:8080/reload",
    timeout=60
)

print("Oxidized reload triggered")
