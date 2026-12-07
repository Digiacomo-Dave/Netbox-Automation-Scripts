class PrefixListGenerator(Script):

    class Meta:
        name = "Generate Prefix-List"
        description = (
            "Generate a Cisco prefix-list from existing NetBox prefix data. "
            "This script does not modify NetBox."
        )
        commit_default = False
        scheduling_enabled = False
        field_order = (
            "site",
            "prefixes",
            "prefix_list_name",
        )

    site = ObjectVar(
        label="Site",
        model=Site,
        required=True,
        selector=True,
        description="Select the site containing the desired prefixes.",
    )

    prefixes = MultiObjectVar(
        label="Prefixes",
        model=Prefix,
        required=True,
        selector=True,
        query_params={
            "site_id": "$site",
        },
        description=(
            "Select one or more prefixes assigned to the selected site."
        ),
    )

    prefix_list_name = StringVar(
        label="Prefix-List Name",
        required=True,
        description="Example: PL-DUBLIN-NETWORKS",
    )

    def run(self, data, commit):
        site = data["site"]
        prefix_list_name = data["prefix_list_name"].strip().upper()

        selected_prefixes = sorted(
            data["prefixes"],
            key=lambda prefix_object: (
                prefix_object.prefix.version,
                int(prefix_object.prefix.network),
                prefix_object.prefix.prefixlen,
            ),
        )

        config_lines = []

        for sequence, prefix_object in enumerate(
            selected_prefixes,
            start=1,
        ):
            config_lines.append(
                f"ip prefix-list {prefix_list_name} "
                f"seq {sequence * 10} permit {prefix_object.prefix}"
            )

        config = "\n".join(config_lines)

        self.log_success(
            f"Generated {prefix_list_name} from "
            f"{len(selected_prefixes)} prefixes assigned to {site.name}."
        )

        self.log_info(
            "No NetBox objects were created or modified."
        )

        return config
