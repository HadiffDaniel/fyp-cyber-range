"""Catalogue of training scenarios offered by the portal.

Each scenario maps to a Heat template under scenarios/<folder>/template.yaml.
Stack names are g<group>-<key>, VM names are g<group>-<key>-<role>.
"""

CHECKLIST = [
    "Required activity demonstrated",
    "Network activity captured",
    "Suspicious activity identified",
    "Appropriate defence / mitigation demonstrated",
    "Evidence submitted",
]

VERDICTS = ["PASS", "NEEDS IMPROVEMENT", "FAIL"]

SCENARIOS = {
    "arp": {
        "name": "ARP Spoofing & Detection",
        "template": "scenarios/arp-spoofing/template.yaml",
        "summary": "Man-in-the-middle on a local network. The attacker poisons "
                   "the victim's ARP cache; the defender detects and mitigates it.",
        "roles": [
            {"role": "attacker", "os": "Kali Linux", "user": "kali", "host": 10,
             "task": "Poison the victim's ARP cache so traffic for the defender "
                     "is sent to you (arpspoof). Record what you observe."},
            {"role": "defender", "os": "Ubuntu", "user": "ubuntu", "host": 20,
             "task": "Detect the spoofing (arpwatch / tshark: one MAC answering "
                     "for two IPs) and apply a mitigation such as a static ARP entry."},
            {"role": "victim", "os": "Ubuntu", "user": "ubuntu", "host": 30,
             "task": "Keep talking to the defender (ping). Compare 'ip neigh' "
                     "before and after the attack."},
        ],
    },
    "dos": {
        "name": "DoS Attack & Defence",
        "template": "scenarios/dos-attack/template.yaml",
        "summary": "A SYN flood against the victim's web server. Detection and "
                   "mitigation are performed on the targeted host.",
        "roles": [
            {"role": "attacker", "os": "Kali Linux", "user": "kali", "host": 10,
             "task": "Confirm the web server responds, then run a controlled SYN "
                     "flood (hping3) against port 80 for a short period."},
            {"role": "defender", "os": "Ubuntu", "user": "ubuntu", "host": 20,
             "task": "Log in to the victim host, capture the flood (tcpdump), "
                     "measure its impact and block the source with iptables."},
            {"role": "victim", "os": "Ubuntu", "user": "ubuntu", "host": 30,
             "task": "Runs Apache on port 80. Measure response time before, "
                     "during and after mitigation (curl)."},
        ],
    },
    "recon": {
        "name": "Reconnaissance & Packet Analysis",
        "template": "scenarios/recon-analysis/template.yaml",
        "summary": "The attacker maps the network; the analyst captures the "
                   "probes and identifies the scan from the traffic alone.",
        "roles": [
            {"role": "attacker", "os": "Kali Linux", "user": "kali", "host": 10,
             "task": "Discover live hosts (nmap -sn) and their open services "
                     "(nmap -sS). Report what you found."},
            {"role": "analyst", "os": "Ubuntu", "user": "ubuntu", "host": 20,
             "task": "Capture traffic (tcpdump -w), then use tshark to identify "
                     "the scanner, the scan type and the ports probed."},
            {"role": "victim", "os": "Ubuntu", "user": "ubuntu", "host": 30,
             "task": "Runs web and SSH services. Capture locally to confirm "
                     "the probes reached you."},
        ],
    },
}

STATUS_LABELS = {
    "CREATE_IN_PROGRESS": "Deploying",
    "CREATE_COMPLETE": "Ready",
    "CREATE_FAILED": "Failed",
    "DELETE_IN_PROGRESS": "Resetting",
    "DELETE_FAILED": "Reset failed",
}


def status_label(status):
    return STATUS_LABELS.get(status, status or "Not deployed")
