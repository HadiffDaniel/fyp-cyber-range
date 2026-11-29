# Wi-Fi access point (student wireless)

Router: FiberHome SR1041Y (Unifi), used as a plain access point. Passwords are not stored here.

| Setting | Value |
|---|---|
| SSID 2.4G / 5G | CyberRange-Lab / CyberRange-Lab-5G (WPA2-PSK, AES) |
| Extra SSIDs (SSID2-4) | Disabled |
| LAN IP | 192.168.40.2/24 |
| DHCP server | Off (PC5 dnsmasq serves VLAN 40 via switch ip helper) |
| WAN port | Not connected |
| Uplink | Router LAN port -> switch Gi 1/9 (VLAN 40 untagged) |

Students: join CyberRange-Lab, open 172.16.20.15 or portal.lab (redirects to HTTPS).
STUDENT-IN ACL allows only DHCP (67), DNS (53) and HTTP/HTTPS (80/443) to PC5.
PC5 DNS answers local names only (no-resolv), so students still cannot reach the internet.
iOS needs a DNS server in DHCP before Safari will use a Wi-Fi with no internet.
