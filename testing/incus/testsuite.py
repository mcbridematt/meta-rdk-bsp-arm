#!/usr/bin/env python3

import argparse
import sys
import os
import re
import time
import unittest
from urllib.parse import unquote, urlparse

import pyincusd
from pyincusd.exceptions import NotFoundException
from pyincusd.local import Client
from pyincusd.models.instance_exec_post import InstanceExecPost
from pyincusd.models.instance_state_put import InstanceStatePut


SOCKET_PATH = os.getenv("INCUS_SOCKET", "/var/lib/incus/unix.socket")

def field(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def filename_from_url(url):
    return unquote(urlparse(url).path.rstrip("/").split("/")[-1])


def wait_for(test, description, predicate, timeout=300, interval=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(interval)
    test.fail(f"Timed out waiting for {description}")


def discover_instance_names(api):
    result = Client.run(api.instances_get(project=PROJECT))
    routers = {}
    test_clients = {}

    for endpoint in result.metadata or []:
        name = unquote(urlparse(endpoint).path.rstrip("/").split("/")[-1])

        router_match = re.fullmatch(r"rdkb-ci-test-(\d+)", name)
        if router_match:
            routers[router_match.group(1)] = name
            continue

        client_match = re.fullmatch(r"testclient-(\d+)", name)
        if client_match:
            test_clients[client_match.group(1)] = name

    matching_indices = sorted(routers.keys() & test_clients.keys())

    if len(matching_indices) != 1:
        raise RuntimeError(
            "Expected exactly one router/test-client pair in project "
            f"{PROJECT!r}, but found matching indices {matching_indices}. "
            f"Routers: {routers}; test clients: {test_clients}"
        )

    index = matching_indices[0]
    return routers[index], test_clients[index]


def exec_output_files(api, instance_name):
    try:
        result = Client.run(
            api.instance_exec_outputs_get(
                name=instance_name,
                project=PROJECT,
            )
        )
    except NotFoundException as exc:
        if "exec-output: no such file or directory" in str(exc):
            return set()
        raise

    return {
        filename_from_url(url)
        for url in (result.metadata or [])
    }


def read_exec_output(api, instance_name, filename):
    async def fetch():
        response = await api.instance_exec_output_get_without_preload_content(
            name=instance_name,
            filename=filename,
            project=PROJECT,
            _headers={"Accept": "application/octet-stream"},
        )
        try:
            return await response.aread()
        finally:
            await response.aclose()

    return Client.run(fetch()).decode("utf-8", errors="replace")


def exec_command(api, operations, instance_name, command, check=True):
    existing_files = exec_output_files(api, instance_name)

    result = Client.run(
        api.instance_exec_post(
            name=instance_name,
            project=PROJECT,
            var_exec=InstanceExecPost(
                command=command,
                interactive=False,
                record_output=True,
                wait_for_websocket=False,
            ),
        )
    )

    operation = result.metadata
    operation_id = field(operation, "id")
    if not operation_id:
        raise RuntimeError(f"Exec operation did not return an ID: {result}")

    completed = Client.run(
        operations.operation_wait_get(operation_id, timeout=-1)
    ).metadata

    operation_error = field(completed, "err", "")
    if check and operation_error:
        raise RuntimeError(
            f"Command failed: {command!r}\n{operation_error}"
        )

    new_files = exec_output_files(api, instance_name) - existing_files
    stdout_files = sorted(
        name
        for name in new_files
        if name.endswith(".stdout") or name.endswith("_stdout")
    )

    if not stdout_files:
        raise RuntimeError(
            f"No recorded stdout appeared for operation {operation_id}. "
            f"New files: {sorted(new_files)}"
        )

    stdout = "".join(
        read_exec_output(api, instance_name, name)
        for name in stdout_files
    )

    operation_metadata = field(completed, "metadata", {}) or {}
    return_code = field(operation_metadata, "return")

    if check and return_code not in (None, 0):
        raise RuntimeError(
            f"Command exited with status {return_code}: "
            f"{command!r}\n{stdout}"
        )

    return stdout


def instance_state(api, name):
    result = Client.run(
        api.instance_state_get(name=name, project=PROJECT)
    )
    return result.metadata


def global_addresses(state, interface_name):
    network = field(state, "network", {}) or {}
    interface = field(network, interface_name, {}) or {}
    return [
        address
        for address in (field(interface, "addresses", []) or [])
        if field(address, "scope") == "global"
    ]


def address_of_family(addresses, family):
    return next(
        (
            field(address, "address")
            for address in addresses
            if field(address, "family") == family
        ),
        None,
    )


class RouterNetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = Client(socket_path=SOCKET_PATH)
        cls.api = pyincusd.InstancesApi(cls.client)
        cls.operations = pyincusd.OperationsApi(cls.client)
        cls.router_name, cls.testclient_name = discover_instance_names(cls.api)

        print(f"Using project: {PROJECT}")
        print(f"Using router: {cls.router_name}")
        print(f"Using test client: {cls.testclient_name}")

    def test_01_router_boots(self):
        state = instance_state(self.api, self.router_name)

        if field(state, "status") != "Running":
            response = Client.run(
                self.api.instance_state_put(
                    name=self.router_name,
                    project=PROJECT,
                    state=InstanceStatePut(action="start"),
                )
            )

            operation_id = field(field(response, "metadata"), "id")
            self.assertTrue(
                operation_id,
                "Start request did not return an operation ID",
            )

            operation = Client.run(
                self.operations.operation_wait_get(
                    operation_id,
                    timeout=-1,
                )
            ).metadata

            self.assertFalse(
                field(operation, "err", ""),
                f"Router start operation failed: "
                f"{field(operation, 'err', '')}",
            )

        def is_running():
            state = instance_state(self.api, self.router_name)
            if field(state, "status") == "Running":
                os_info = field(state, "os_info", {}) or {}
                print("\nOS information:")
                print(os_info)
                os_name = field(os_info, "os", "")
                return state if "RDK" in os_name else None
            return None

        wait_for(
            self,
            "router to become Running and report RDK OS information",
            is_running,
        )

        version = exec_command(
            self.api,
            self.operations,
            self.router_name,
            ["cat", "/version.txt"],
        )
        print("\nversion.txt data: ")
        print("----------------------------------------------")
        print(version)
        print("----------------------------------------------")

        self.assertTrue(version, "/version.txt was empty")

    def test_02_router_has_wan_ipv4_and_ipv6(self):
        wan_ipv4 = exec_command(
            self.api,
            self.operations,
            self.router_name,
            [
                "dmcli",
                "eRT",
                "retv",
                "Device.DeviceInfo.X_COMCAST-COM_WAN_IP",
            ],
            check=False,
        ).strip()

        self.assertTrue(wan_ipv4, "dmcli did not report a WAN IPv4 address")
        print(f"Router WAN IPv4 from TR-181: {wan_ipv4}")

        state = instance_state(self.api, self.router_name)
        network = field(state, "network", {}) or {}

        # Find the Incus network interface that owns the IPv4 address reported
        # by TR-181. This avoids hardcoding a WAN interface name.
        matching_interface = None
        matching_ipv6 = None

        for interface_name, interface in network.items():
            addresses = field(interface, "addresses", []) or []
            interface_ipv4 = next(
                (
                    field(address, "address")
                    for address in addresses
                    if field(address, "family") == "inet"
                    and field(address, "address") == wan_ipv4
                ),
                None,
            )

            if interface_ipv4:
                matching_interface = interface_name
                matching_ipv6 = address_of_family(
                    [
                        address
                        for address in addresses
                        if field(address, "scope") == "global"
                    ],
                    "inet6",
                )
                break

        self.assertIsNotNone(
            matching_interface,
            f"TR-181 WAN IPv4 {wan_ipv4} was not found on any Incus-reported "
            "interface",
        )
        self.assertTrue(
            matching_ipv6,
            f"Interface {matching_interface} has the TR-181 WAN IPv4 "
            f"{wan_ipv4}, but no global IPv6 address",
        )

        print(f"WAN interface identified as: {matching_interface}")
        print(f"Router WAN IPv6: {matching_ipv6}")
        
    def test_03_router_brlan0_has_ipv4_and_ipv6(self):
        def lan_addresses():
            state = instance_state(self.api, self.router_name)
            addresses = global_addresses(state, "brlan0")
            ipv4 = address_of_family(addresses, "inet")
            ipv6 = address_of_family(addresses, "inet6")
            return (ipv4, ipv6) if ipv4 and ipv6 else None

        ipv4, ipv6 = wait_for(
            self,
            "global IPv4 and IPv6 addresses on brlan0",
            lan_addresses,
        )
        print(f"Router LAN IPv4: {ipv4}")
        print(f"Router LAN IPv6: {ipv6}")

    def test_04_client_gets_addresses_and_reaches_router(self):
        def client_addresses():
            state = instance_state(self.api, self.testclient_name)
            addresses = global_addresses(state, "eth0")
            ipv4 = address_of_family(addresses, "inet")
            ipv6 = address_of_family(addresses, "inet6")
            return (ipv4, ipv6) if ipv4 and ipv6 else None

        client_ipv4, client_ipv6 = wait_for(
            self,
            "test client to receive global IPv4 and IPv6 addresses",
            client_addresses,
        )
        print(f"Test client IPv4: {client_ipv4}")
        print(f"Test client IPv6: {client_ipv6}")

        lan_state = instance_state(self.api, self.router_name)
        lan_addresses = global_addresses(lan_state, "brlan0")
        router_ipv4 = address_of_family(lan_addresses, "inet")
        router_ipv6 = address_of_family(lan_addresses, "inet6")

        self.assertTrue(
            router_ipv4,
            "Router has no global IPv4 address on brlan0",
        )
        self.assertTrue(
            router_ipv6,
            "Router has no global IPv6 address on brlan0",
        )

        exec_command(
            self.api,
            self.operations,
            self.testclient_name,
            ["ping", "-c", "1", "-W", "5", router_ipv4],
        )
        exec_command(
            self.api,
            self.operations,
            self.testclient_name,
            ["ping", "-6", "-c", "1", "-W", "5", router_ipv6],
        )


parser = argparse.ArgumentParser()
parser.add_argument(
    "project",
    nargs="?",
    default=os.getenv("INCUS_PROJECT", "rdkb-test-1234"),
    help="Incus project to test",
)
args, unittest_args = parser.parse_known_args()

PROJECT = args.project

if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], *unittest_args], verbosity=2)
