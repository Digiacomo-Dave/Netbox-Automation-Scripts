class CreateSwitch(Script):
    """
    Create a standalone switch or a NetBox Virtual Chassis.

    Standalone example:
        Base hostname: brw-access-01
        Stack members: 1

        Created device:
            brw-access-01

    Stack example:
        Base hostname: brw-access-01
        Stack members: 4

        Created virtual chassis:
            brw-access-01

        Created member devices:
            brw-access-01-1
            brw-access-01-2
            brw-access-01-3
            brw-access-01-4
    """

    class Meta:
        name = "Create New Switch"
        description = ("Create a standalone switch or switch stack in an existing site."
        )
        field_order = [
            "hostname",
            "site",
            "switch_type",
            "device_type",
            "management_ip",
            "stack_members",
            "status",
        ]
        commit_default = True

    hostname = StringVar(
        label="Device Hostname",
        description=(
            "For a standalone switch, this becomes the device name. "
            "For a stack, member names are generated as hostname-1, "
            "hostname-2, and so on."
        ),
        required=True,
    )

    site = ObjectVar(
        model=Site,
        label="Site",
        description="Select an existing NetBox site.",
        required=True,
    )

    switch_type = ChoiceVar(
        label="Switch Type",
        description="The selected type determines the NetBox device role.",
        choices=(
            ("access", "Access"),
            ("core", "Core"),
            ("dmz", "DMZ"),
        ),
        required=True,
    )

    device_type = ObjectVar(
        model=DeviceType,
        label="Device model",
        description=(
            "All stack members will use this Device Type in this version."
        ),
        required=True,
    )

    management_ip = IPAddressWithMaskVar(
        label="Management IP address",
        description="Enter the address with its prefix length, such as 10.1.2.3/24.",
        required=True,
    )

    stack_members = IntegerVar(
        label="Stack members",
        description=(
            "Enter 1 for a standalone switch or 2 through 8 for a switch stack."
        ),
        min_value=1,
        max_value=MAX_STACK_MEMBERS,
        default=1,
        required=True,
    )

    status = ChoiceVar(
        label="Device status",
        description="New switches normally begin in Planned status.",
        choices=(
            (DeviceStatusChoices.STATUS_PLANNED, "Planned"),
            (DeviceStatusChoices.STATUS_ACTIVE, "Active"),
        ),
        default=DeviceStatusChoices.STATUS_PLANNED,
        required=True,
    )

    def clean_hostname(self, hostname):
        """
        Normalize and perform basic validation on the base hostname.
        """
        hostname = hostname.strip().upper()

        if not hostname:
            raise ValidationError("A hostname is required.")

        if hostname.startswith("-") or hostname.endswith("-"):
            raise ValidationError(
                "The hostname cannot begin or end with a hyphen."
            )
        allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._")
        invalid_characters = sorted(set(hostname) - allowed)

        if invalid_characters:
            raise ValidationError(
                "The hostname contains unsupported characters: "
                + ", ".join(invalid_characters)
            )

        return hostname

    def get_device_role(self, switch_type):
        """
        Resolve the selected switch type to an existing DeviceRole.
        """
        role_slug = SWITCH_TYPE_ROLE_SLUGS[switch_type]

        try:
            return DeviceRole.objects.get(slug=role_slug)
        except DeviceRole.DoesNotExist:
            raise ValidationError(
                f'No device role exists with the slug "{role_slug}". '
                "Update SWITCH_TYPE_ROLE_SLUGS at the top of this script "
                "to match your NetBox device role slugs."
            )

    def get_device_names(self, hostname, stack_members):
        """
        Return the complete set of device names that will be created.
        """
        if stack_members == 1:
            return [hostname]

        return [
            f"{hostname}-{position}"
            for position in range(1, stack_members + 1)
        ]

    def validate_device_names(self, device_names):
        """
        Prevent collisions with existing NetBox device names.
        """
        existing_names = list(
            Device.objects.filter(name__in=device_names).values_list(
                "name", flat=True
            )
        )

        if existing_names:
            raise ValidationError(
                "The following device names already exist: "
                + ", ".join(sorted(existing_names))
            )

    def validate_virtual_chassis_name(self, hostname, stack_members):
        """
        Prevent a stack from reusing an existing Virtual Chassis name.
        """
        if stack_members == 1:
            return

        if VirtualChassis.objects.filter(name=hostname).exists():
            raise ValidationError(
                f'A virtual chassis named "{hostname}" already exists.'
            )

    def validate_management_ip(self, management_ip):
        """
        Ensure the management IP is not already present in NetBox.
        """
        if IPAddress.objects.filter(address=management_ip).exists():
            existing_ip = IPAddress.objects.get(address=management_ip)

            raise ValidationError(
                f"The management IP {management_ip} already exists in NetBox "
                f"as IP address ID {existing_ip.pk}."
            )

    def create_device(
        self,
        *,
        name,
        site,
        device_type,
        role,
        status,
        virtual_chassis=None,
        vc_position=None,
        vc_priority=None,
    ):
        """
        Create and validate one Device object.
        """
        device = Device(
            name=name,
            site=site,
            device_type=device_type,
            role=role,
            status=status,
            virtual_chassis=virtual_chassis,
            vc_position=vc_position,
            vc_priority=vc_priority,
        )

        device.full_clean()
        device.save()

        self.log_success(f"Created device {device.name}", obj=device)
        return device

    def get_or_create_management_interface(self, device):
        """
        Use an existing management interface from the Device Type when
        available. Otherwise, create a virtual management interface.
        """
        interface = Interface.objects.filter(
            device=device,
            name=MANAGEMENT_INTERFACE_NAME,
        ).first()

        if interface:
            self.log_info(
                f"Using existing interface {interface.name} on {device.name}",
                obj=interface,
            )
            return interface

        interface = Interface(
            device=device,
            name=MANAGEMENT_INTERFACE_NAME,
            type=InterfaceTypeChoices.TYPE_VIRTUAL,
            enabled=True,
            mgmt_only=True,
            description="NETWORK.MGMT.VLAN.99",
        )

        interface.full_clean()
        interface.save()

        self.log_success(
            f"Created management interface {interface.name} on {device.name}",
            obj=interface,
        )
        return interface

    def renumber_stack_interfaces(self, device, stack_position):
        """
        Renumber stack-aware physical interfaces based on the device's
        Virtual Chassis position.

        Examples for stack position 2:
            GigabitEthernet1/0/1     -> GigabitEthernet2/0/1
            TenGigabitEthernet1/1/1  -> TenGigabitEthernet2/1/1
            FortyGigabitEthernet1/1/1 -> FortyGigabitEthernet2/1/1

        Interfaces without a slash, including Vlan99, Loopback0, and
        Port-channel1, are not modified.

        Interfaces whose first numeric component is not 1 are also left alone.
        This helps avoid changing a dedicated interface such as
        GigabitEthernet0/0.
        """

        if stack_position == 1:
            return

        interfaces = Interface.objects.filter(device=device)

        for interface in interfaces:
            match = re.match(
                r"^(?P<prefix>[A-Za-z-]+)"
                r"(?P<member>\d+)"
                r"(?P<suffix>/.*)$",
                interface.name,
            )

            if not match:
                continue

            current_member = int(match.group("member"))

            # Device Type interface templates are expected to use member 1.
            # Do not alter interfaces such as GigabitEthernet0/0.
            if current_member != 1:
                continue

            old_name = interface.name

            new_name = (
                f"{match.group('prefix')}"
                f"{stack_position}"
                f"{match.group('suffix')}"
            )

            interface.name = new_name
            interface.full_clean()
            interface.save()

            self.log_success(
                f"Renamed {device.name} interface "
                f"{old_name} to {new_name}",
                obj=interface,
            )


    def assign_management_ip(self, device, interface, management_ip):
        """
        Create the management IP, assign it to the interface, and set it
        as the device's primary IPv4 address.
        """
        ip_address = IPAddress(
            address=management_ip,
            status="active",
            assigned_object=interface,
            description=f"Primary management IP for {device.name}",
        )

        ip_address.full_clean()
        ip_address.save()

        device.primary_ip4 = ip_address
        device.full_clean()
        device.save()

        self.log_success(
            f"Assigned {ip_address.address} to "
            f"{device.name} {interface.name}",
            obj=ip_address,
        )

        self.log_success(
            f"Set {ip_address.address} as the primary IPv4 address "
            f"for {device.name}",
            obj=device,
        )

        return ip_address

    @transaction.atomic
    def run(self, data, commit):
        hostname = self.clean_hostname(data["hostname"])
        site = data["site"]
        switch_type = data["switch_type"]
        device_type = data["device_type"]
        management_ip = data["management_ip"]
        stack_members = data["stack_members"]
        status = data["status"]

        role = self.get_device_role(switch_type)
        device_names = self.get_device_names(hostname, stack_members)

        self.validate_device_names(device_names)
        self.validate_virtual_chassis_name(hostname, stack_members)
        self.validate_management_ip(management_ip)

        self.log_info(
            f"Provisioning {stack_members} switch member(s) at site {site.name}"
        )
        self.log_info(f"Device type: {device_type}")
        self.log_info(f"Device role: {role.name}")
        self.log_info(f"Management IP: {management_ip}")

        #
        # Standalone switch
        #
        if stack_members == 1:
            device = self.create_device(
                name=hostname,
                site=site,
                device_type=device_type,
                role=role,
                status=status,
            )

            management_interface = self.get_or_create_management_interface(
                device
            )

            self.assign_management_ip(
                device,
                management_interface,
                management_ip,
            )

            return (
                f"Created standalone switch {device.name} at {site.name}. "
                f"Primary management IP: {management_ip}"
            )

        #
        # Switch stack
        #
        virtual_chassis = VirtualChassis(name=hostname)
        virtual_chassis.full_clean()
        virtual_chassis.save()

        self.log_success(
            f"Created virtual chassis {virtual_chassis.name}",
            obj=virtual_chassis,
        )

        members = []

        for position, device_name in enumerate(device_names, start=1):
            # Higher priority for lower-numbered stack members.
            # Member 1 = 15, member 2 = 14, etc.
            vc_priority = max(1, 16 - position)

            member = self.create_device(
                name=device_name,
                site=site,
                device_type=device_type,
                role=role,
                status=status,
                virtual_chassis=virtual_chassis,
                vc_position=position,
                vc_priority=vc_priority,
            )

            self.renumber_stack_interfaces(
                device=member,
                stack_position=position,
            )
            
            members.append(member)

        master = members[0]

        virtual_chassis.master = master
        virtual_chassis.full_clean()
        virtual_chassis.save()

        self.log_success(
            f"Set {master.name} as the virtual chassis master",
            obj=virtual_chassis,
        )

        # The management IP belongs to the stack master/member 1.
        management_interface = self.get_or_create_management_interface(master)

        self.assign_management_ip(
            master,
            management_interface,
            management_ip,
        )

        member_summary = ", ".join(member.name for member in members)

        return (
            f"Created virtual chassis {virtual_chassis.name} with "
            f"{stack_members} members: {member_summary}. "
            f"Master: {master.name}. "
            f"Primary management IP: {management_ip}"
        )
