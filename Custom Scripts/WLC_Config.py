class Generate9800Config(Script):

    class Meta:
        name = "Generate Cisco 9800 Site Config"
        description = (
            "Generate Cisco 9800 wireless configuration "
            "from NetBox site data"
        )

    #
    # Script inputs
    #
    site = ObjectVar(
        model=Site,
        required=True,
        description="Select the site"
    )

    include_acme_hh = BooleanVar(
        label="Include ACME_HH WLAN",
        description=(
            "Generate the optional ACME_HH SSID and VLAN 250 "
            "configuration"
        ),
        default=False
    )

    acme_hh_wlan_id = IntegerVar(
        label="ACME_HH WLAN ID",
        description=(
            "Enter the Cisco 9800 WLAN ID to assign to ACME_HH"
        ),
        required=False,
        min_value=1
    )

    include_acme_av = BooleanVar(
        label="Include ACME_AV WLAN",
        description=(
            "Generate the optional ACME_AV SSID and VLAN 200 "
            "configuration"
        ),
        default=False
    )

    acme_av_wlan_id = IntegerVar(
        label="ACME_AV WLAN ID",
        description=(
            "Enter the Cisco 9800 WLAN ID to assign to ACME_AV"
        ),
        required=False,
        min_value=1
    )

    def run(self, data, commit):
        site = data["site"]

        include_acme_hh = data.get(
            "include_acme_hh",
            False
        )

        acme_hh_wlan_id = (
            data.get("acme_hh_wlan_id")
            or ""
        )

        include_acme_av = data.get(
            "include_acme_av",
            False
        )

        acme_av_wlan_id = (
            data.get("acme_av_wlan_id")
            or ""
        )


        #
        # Site information
        #
        # Facility contains the site code.
        #
        site_code = (
            site.facility.upper()
            if site.facility
            else ""
        )

        description = (
            site.name
            or ""
        )

        #
        # Country
        #
        # No default country is supplied. If the custom field does
        # not exist or has no value, the generated value is blank.
        #
        country = (
            site.custom_field_data.get("country")
            or ""
        )

        #
        # Controller IDs from Site Object custom fields
        #
        # NetBox stores the Device IDs in custom_field_data.
        #
        primary_wlc_id = (
            site.custom_field_data.get("primary_wlc")
        )

        secondary_wlc_id = (
            site.custom_field_data.get("secondary_wlc")
        )

        #
        # Resolve the custom-field IDs to Device objects.
        #
        # filter().first() returns None instead of raising an
        # exception if no matching Device exists.
        #
        primary_wlc = (
            Device.objects.filter(
                pk=primary_wlc_id
            ).first()
            if primary_wlc_id
            else None
        )

        secondary_wlc = (
            Device.objects.filter(
                pk=secondary_wlc_id
            ).first()
            if secondary_wlc_id
            else None
        )

        #
        # Controller names
        #
        primary_wlc_name = (
            primary_wlc.name
            if primary_wlc
            else ""
        )

        secondary_wlc_name = (
            secondary_wlc.name
            if secondary_wlc
            else ""
        )

        #
        # Primary controller IP and regional NTP server
        #
        # These are selected using the primary WLC name.
        # Unknown WLC names produce blank values.
        #
        controller_settings = CONTROLLER_SETTINGS.get(
            primary_wlc_name.upper(),
            {}
        )

        primary_ip = (
            controller_settings.get("primary_ip")
            or ""
        )

        ntp_server = (
            controller_settings.get("ntp_server")
            or ""
        )

        #
        # Secondary controller IP
        #
        # This is obtained from the Device primary IPv4 address
        # stored in NetBox.
        #
        secondary_ip = ""

        if secondary_wlc and secondary_wlc.primary_ip4:
            secondary_ip = str(
                secondary_wlc.primary_ip4.address.ip
            )

        #
        # Jinja rendering context
        #
        context = {
            "SITE_CODE": site_code,
            "DESCRIPTION": description,
            "COUNTRY": country,
            "NTP_SERVER": ntp_server,
            "PRIMARY_HA_HOST": primary_wlc_name,
            "PRIMARY_HA_IP": primary_ip,
            "SECONDARY_HA_HOST": secondary_wlc_name,
            "SECONDARY_HA_IP": secondary_ip,
            "INCLUDE_ACME_HH": include_acme_hh,
            "INCLUDE_ACME_AV": include_acme_av,
            "ACME_HH_WLAN_ID": acme_hh_wlan_id,
            "ACME_AV_WLAN_ID": acme_av_wlan_id,
        }

        #
        # Cisco 9800 Jinja template
        #
        template_text = """
!POLICY TAG
wireless tag policy {{ SITE_CODE }}-PolTag
 description "ACME_CORP-195, ACME_GUEST-196"
 wlan Global-ACME_CORP-WLANProf policy Global-Corp-PolProf
 wlan Global-ACME_GUEST-WLANProf policy Global-Guest-PolProf

!SITE POLICY

!AP JOIN PROFILE
ap profile {{ SITE_CODE }}-APJProf
 capwap timers fast-heartbeat-timeout 1
 capwap window size 10
 capwap backup primary {{ PRIMARY_HA_HOST }} {{ PRIMARY_HA_IP }}
 capwap backup secondary {{ SECONDARY_HA_HOST }} {{ SECONDARY_HA_IP }}
 country {{ COUNTRY }}
 description "{{ DESCRIPTION }}"
 mgmtuser username APadmin password 0 password1234 secret 0 password1234
 ntp ip {{ NTP_SERVER }}
 no rogue detection enable
 ssh
 statistics ap-system-monitoring enable
 syslog host 255.255.255.255
 ! timezone delta hour - UPDATE REQUIRED

!FLEX PROFILE
wireless profile flex {{ SITE_CODE }}-FlexProf
 description "{{ DESCRIPTION }}, native VLAN 99"
 ip http client proxy 0.0.0.0 0
 native-vlan-id 99
 vlan-name USER.WIFI.VLAN.195
  vlan-id 195
 vlan-name GUEST.WIFI.VLAN.196
  vlan-id 196

!SITE TAG
wireless tag site {{ SITE_CODE }}-SiteTag
 ap-profile {{ SITE_CODE }}-APJProf
 description "{{ DESCRIPTION }}"
 flex-profile {{ SITE_CODE }}-FlexProf
 no local-site

!RADIO POLICY

!RF PROFILE
ap dot11 24ghz rf-profile {{ SITE_CODE }}-Typical_Density-RF24GHz
 description "{{ DESCRIPTION }} Typical Density 2.4GHz"
 rate RATE_11M disable
 rate RATE_12M mandatory
 rate RATE_1M disable
 rate RATE_24M supported
 rate RATE_2M disable
 rate RATE_5_5M disable
 rate RATE_6M disable
 no shutdown

ap dot11 5ghz rf-profile {{ SITE_CODE }}-Typical_Density-FR5GHZ
 description "{{ DESCRIPTION }} Typical Density 5GHZ"
 rate RATE_12M mandatory
 rate RATE_24M mandatory
 rate RATE_6M mandatory
 no shutdown

!RADIO PROFILE
wireless profile radio {{ SITE_CODE }}-RadioProf
 antenna count 0
 description "{{ DESCRIPTION }}"

!RF TAG
wireless tag rf {{ SITE_CODE }}-Typical-RFTag
 24ghz-rf-policy {{ SITE_CODE }}-Typical_Density-RF24GHz
 5ghz-rf-policy {{ SITE_CODE }}-Typical_Density-FR5GHZ
 description "{{ DESCRIPTION }}"

{% if INCLUDE_ACME_HH %}
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
! OPTIONAL ACME_HH WLAN CONFIGURATION
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!

!ACME_HH WLAN PROFILE
wlan {{ SITE_CODE }}-ACME_HH_WLANProf {{ ACME_HH_WLAN_ID }} ACME_HH
 security wpa psk set-key ascii 0 password1234
 no security wpa akm dot1x
 security wpa akm psk
 no shutdown

!ACME_HH POLICY PROFILE
wireless profile policy {{ SITE_CODE }}-ACME_HH-VLAN250-PolProf
 no central dhcp
 no central switching
 description "{{ DESCRIPTION }} - Vlan250 - ACME_HH"
 session-timeout 28800
 vlan 250
 no shutdown

!ADD ACME_HH TO THE EXISTING POLICY TAG
wireless tag policy {{ SITE_CODE }}-PolTag
 wlan {{ SITE_CODE }}-ACME_HH_WLANProf policy {{ SITE_CODE }}-ACME_HH-VLAN250-PolProf

!ADD VLAN 250 TO THE EXISTING FLEX PROFILE
wireless profile flex {{ SITE_CODE }}-FlexProf
 vlan-name ACME_HH.WIFI.VLAN250
  vlan-id 250
{% endif %}


{% if INCLUDE_ACME_AV %}
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
! OPTIONAL ACME_AV WLAN CONFIGURATION
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!

!ACME_AV WLAN PROFILE
wlan {{SITE_CODE}}-ACME_AV-WLANProf {{ ACME_AV_WLAN_ID }} ACME_AV
 no security ft adaptive
 security wpa psk set-key ascii 0 password1234
 no security wpa akm dot1x
 security wpa akm psk
 no shutdown

!ADD ACME_AV TO THE EXISTING POLICY TAG
 wireless tag policy {{SITE_CODE}}-PolTag
 wlan {{SITE_CODE}}-ACME_AV-WLANProf policy Global-ACME_AV-PolProf

!ADD VLAN 250 TO THE EXISTING FLEX PROFILE
wireless profile flex {{ SITE_CODE }}-FlexProf
 vlan-name AV.VLAN.200
  vlan-id 200
{% endif %}



"""

        #
        # Render and return configuration
        #
        rendered = Template(
            template_text
        ).render(**context).strip()

        self.log_success(
            f"Generated Cisco 9800 configuration for {site.name}"
        )

        return rendered
