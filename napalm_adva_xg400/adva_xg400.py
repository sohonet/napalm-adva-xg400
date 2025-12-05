# -*- coding: utf-8 -*-
# Copyright 2016 Dravetech AB. All rights reserved.
#
# The contents of this file are licensed under the Apache License, Version 2.0
# (the "License"); you may not use this file except in compliance with the
# License. You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
# WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
# License for the specific language governing permissions and limitations under
# the License.

"""
Napalm driver for AdvaXG400.

Read https://napalm.readthedocs.io for more information.
"""

import re
import time

from napalm.base import NetworkDriver
from napalm.base.helpers import textfsm_extractor
from napalm.base.exceptions import (
    ConnectionException,
    SessionLockedException,
    MergeConfigException,
    ReplaceConfigException,
    CommandErrorException,
)
from netmiko import ConnectHandler


class AdvaXG400Driver(NetworkDriver):
    """Napalm driver for AdvaXG400."""

    def __init__(self, hostname, username, password, timeout=60, optional_args=None):
        """Constructor."""
        self.device = None
        self.hostname = hostname
        self.username = username
        self.password = password
        self.timeout = timeout
        self.port = 22

        if timeout is None:
            self.timeout = 60

        if optional_args is None:
            optional_args = {}
        self.optional_args = optional_args

    def open(self):
        """Implement the NAPALM method open (mandatory)"""

        device = {
            'device_type':"generic",
            'ip':self.hostname,
            'port':self.port,
            'username':self.username,
            'password':self.password,
            'timeout':self.timeout,
            'conn_timeout':self.timeout,
            'auth_timeout':self.timeout,
            'verbose':False,
        }
        device.update(self.optional_args)

        try:
            self.device = ConnectHandler(**device)
            self.device.session_preparation()
            self.device.send_command("", expect_string=r">")

        except Exception:
            raise ConnectionException(
                "Cannot connect to device: %s:%s" % (self.hostname, self.port)
            )

    def close(self):
        """Implement the NAPALM method close (mandatory)"""
        self.device.disconnect()
    
    def send_command(self, command_list, expect_string=r">"):
        """Convenience function for self.device.send_command
        Supports a single command, or a list of commands
        """
        if type(command_list) == str:
            return self.device.send_command(command_list, expect_string=expect_string)

        return self.device.send_multiline(command_list, expect_string=expect_string)

    def is_alive(self):
        try:
            self.send_command("")
            return {"is_alive": True}
        except AttributeError:
            return {"is_alive": False}
    
    def get_facts(self):
        # Get system information from the device
        show_system = self.send_command("show")
        system_info = textfsm_extractor(self, "show_system", show_system)[0]
        show_inventory = self.send_command("show inventory")
        serial_number = textfsm_extractor(self, "show_inventory", show_inventory)[0]
        show_software = self.send_command("show software manifest active")
        version = textfsm_extractor(self, "show_software", show_software)[0]

        show_interface = self.send_command("show interface")
        interfaces = textfsm_extractor(self, "show_interface", show_interface)
        interface_list = [i["interface"] for i in interfaces]

        # Calculate the uptime in number of seconds
        uptime = 0
        if system_info["uptimedays"]:
            uptime += int(system_info["uptimedays"]) * 86400
        if system_info["uptimehours"]:
            uptime += int(system_info["uptimehours"]) * 3600
        if system_info["uptimeminutes"]:
            uptime += int(system_info["uptimeminutes"]) * 60
        if system_info["uptimeseconds"]:
            uptime += int(system_info["uptimeseconds"])
        
        return {
            "hostname": system_info["hostname"],
            "fqdn": system_info["hostname"]
            if "." in system_info["hostname"]
            else "false",
            "vendor": "Adva",
            "model": system_info["model"],
            "serial_number": serial_number["serial"],
            "interface_list": interface_list,
            "os_version": version["version"],
            "uptime": float(uptime),
        }
    
    def get_config(self, retrieve="all"):
        """Implementation of get_config for Adva XG400 Series.

        Platform does not support candidate configs, and startup and running configs are identical.

        The config retrieval process is asynchronous and requires:
        1. Generate config file
        2. Wait for async operation to complete
        3. Retrieve the generated config
        4. Clean up the config file
        """

        configs = {
            "startup": "",
            "running": "",
            "candidate": "",
        }

        config_filename = "napalm-config"

        # Generate the config file
        generate_output = self.send_command(f"execute config-script generate filename {config_filename} format cli")

        # Extract async operation number from output
        match = re.search(r'show async-operation (\d+)', generate_output)
        if not match:
            raise CommandErrorException(
                f"Failed to extract async operation number from: {generate_output}"
            )
        async_op_number = match.group(1)

        # Poll for async operation completion (max 10 seconds)
        max_wait_time = 10
        poll_interval = 2
        max_attempts = max_wait_time // poll_interval

        for attempt in range(max_attempts):
            time.sleep(poll_interval)

            check_output = self.send_command(f"show async-operation {async_op_number}")

            # Check if state is finished using regex
            if re.search(r'state:\s+finished', check_output):
                break
        else:
            # If we exhausted all attempts without finding "finished"
            raise CommandErrorException(
                f"Async operation {async_op_number} did not complete within {max_wait_time} seconds"
            )

        # Retrieve the config file
        config_output = self.send_command(f"show config-script file {config_filename}")

        # Delete the config file
        self.send_command(f"execute config-script remove-file file-name {config_filename}")

        # Set running and startup to the same config (they are identical on this platform)
        if retrieve in ("running", "all"):
            configs["running"] = config_output

        if retrieve in ("startup", "all"):
            configs["startup"] = config_output

        return configs
    
    def _get_port_speed(self, speed):
        # Translate adva port speeds to standard port speeds
        if speed == "100mbps":
            return 100
        elif speed == "1000mbps":
            return 1000
        elif speed == "ety4-10g":
            return 10000
        elif speed == "ety-25g":
            return 25000
        elif speed == "ety5-40g":
            return 40000
        elif speed == "ety6-100g":
            return 100000
        else:
            return -1

    def get_interfaces(self):
        # Get all interfaces
        show_interface = self.send_command("show interface")
        interfaces = textfsm_extractor(self, "show_interface", show_interface)

        result = {}
        # For each interface get more details
        for i in interfaces:
            show_interface_eth = self.send_command(f"show interface {i['interface']}/eth detail")
            interface_details = textfsm_extractor(self, "show_interface_eth_detail", show_interface_eth)[0]

            result[i["interface"]] = {
                "description": i["userlabel"],
                "is_enabled": i["adminstate"] == "is",
                "is_up": i["operationstate"] == "normal",
                "mac_address": interface_details["macaddress"],
                "mtu": interface_details["mtu"],
                "speed": None,
                "last_flapped": -1.0,
            }

            # Get standardised port speed
            if "dcn" in i["interface"]:
                result[i["interface"]]["speed"] = self._get_port_speed(interface_details["negotiatedspeed"])
            else:
                result[i["interface"]]["speed"] = self._get_port_speed(interface_details["layer1"])
        
        return result
    
    def get_interfaces_ip(self):
        # Get all interfaces
        show_interface = self.send_command("show interface")
        interfaces = textfsm_extractor(self, "show_interface", show_interface)

        # Filter to only DCN interfaces
        dcn_interfaces = [i for i in interfaces if "dcn" in i["interface"]]

        # Get MAC address for each DCN interface
        interface_macs = {}
        for i in dcn_interfaces:
            show_detail = self.send_command(f"show interface {i['interface']}/eth detail")
            interface_details = textfsm_extractor(self, "show_interface_eth_detail", show_detail)[0]
            if interface_details["macaddress"]:
                interface_macs[i["interface"]] = interface_details["macaddress"]

        # Get DCN interface config incl. mac address and IP
        show_dcn = self.send_command("show dcn 1 dcn-interface")
        dcn_configs = textfsm_extractor(self, "show_dcn_dcn_interface", show_dcn)

        # Build MAC to IP mapping
        mac_to_ip = {}
        for config in dcn_configs:
            if config.get("macaddress") and config.get("ipaddress"):
                mac_to_ip[config["macaddress"]] = config["ipaddress"]

        # Match interfaces to IPs via MAC address
        result = {}
        for interface, mac in interface_macs.items():
            if mac in mac_to_ip:
                ip, prefix = mac_to_ip[mac].split("/")

                result[interface] = {
                    "ipv4": {
                        ip: {
                            "prefix_length": int(prefix)
                        }
                    },
                    "ipv6": {}
                }

        return result
    
    def get_interfaces_vlans(self):
        # Get all interfaces
        show_interface = self.send_command("show interface")
        interfaces = textfsm_extractor(self, "show_interface", show_interface)
        interface_list = [i["interface"] for i in interfaces]
        # Get all flow points (incl. mgmt flows)
        flow_points = textfsm_extractor(self, "show_interface_fp", show_interface)
        flow_points_list = [i["interface"] for i in flow_points]

        result = {}
        # For each interface get any VLANs from their flow points
        for iface in interface_list:
            result[iface] = {
                "mode": "trunk",
                "access-vlan": -1,
                "trunk-vlans": [],
                "native-vlan": -1,
                "tagged-native-vlan": False
            }

            interface_flow_points = [fp for fp in flow_points_list if f"{iface}/" in fp]
            for fp in interface_flow_points:
                show_fp = self.send_command(f"show interface {fp} detail")
                fp_details = textfsm_extractor(self, "show_interface_fp_detail", show_fp)[0]
                if fp_details["ctag"]:
                    result[iface]["trunk-vlans"].append(fp_details["ctag"])
                vlans = fp_details["vlanmembership"].split(",") if fp_details["vlanmembership"] else []
                result[iface]["trunk-vlans"] += vlans
                
        return result

    def _get_vlan_name(self, fp, connection_details):
        for connection in connection_details:
            if fp in connection["tplist"]:
                return connection["userlabel"]
    
    def get_vlans(self):
        # Get all flow points
        show_interface = self.send_command("show interface")
        show_flow_points = textfsm_extractor(self, "show_interface_fp", show_interface)
        flow_points_list = [i["interface"] for i in show_flow_points]
        # Get connection details (to get the user label for the VLAN name)
        show_connections = self.send_command("show connection detail")
        connection_details = textfsm_extractor(self, "show_connection_detail", show_connections)

        result = {}
        # Get VLANs from flow points
        for fp in flow_points_list:
            interface = fp.rsplit("/", 1)[0]
            show_fp = self.send_command(f"show interface {fp} detail")
            fp_details = textfsm_extractor(self, "show_interface_fp_detail", show_fp)[0]
            if fp_details["ctag"]:
                if fp_details["ctag"] not in result.keys():
                    result[fp_details["ctag"]] = {
                        "name": "",
                        "interfaces": []
                    }
                result[fp_details["ctag"]]["interfaces"].append(interface)
                # If it' a MGMT flow point add that to VLAN name
                if "mgmt" in fp:
                    result[fp_details["ctag"]]["name"] = "MGMT-VLAN"
                else:
                    result[fp_details["ctag"]]["name"] = self._get_vlan_name(fp, connection_details)
            
            vlans = fp_details["vlanmembership"].split(",") if fp_details["vlanmembership"] else []
            for vlan in vlans:
                if vlan not in result.keys():
                    result[vlan] = {
                        "name": "",
                        "interfaces": []
                    }
                result[vlan]["interfaces"].append(interface)
                result[vlan]["name"] = self._get_vlan_name(fp, connection_details)
        
        return result

    def get_static_routes(self):
        return {}

    def get_lldp_neighbors(self):
        return {}
