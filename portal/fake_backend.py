"""In-memory stand-in for cyberrange.py, for testing the UI without OpenStack.

Enabled with PORTAL_FAKE=1. A deployed stack reports 'Deploying' for a few
seconds, then 'Ready'.
"""
import time

from scenarios import SCENARIOS

_stacks = {}


def all_stacks():
    out = {}
    for group, s in _stacks.items():
        status = s["status"]
        if status == "CREATE_IN_PROGRESS" and time.time() - s["t"] > 5:
            s["status"] = status = "CREATE_COMPLETE"
        out[group] = {"key": s["key"], "status": status, "created": s["created"]}
    return out


def group_stack(group):
    return all_stacks().get(group)


def deploy(group, key, vm_password):
    _stacks[group] = {"key": key, "status": "CREATE_IN_PROGRESS", "t": time.time(),
                      "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


def reset(group, key):
    _stacks.pop(group, None)


def servers(group, key):
    if group not in _stacks:
        return []
    ready = all_stacks()[group]["status"] == "CREATE_COMPLETE"
    return [{"name": f"g{group}-{key}-{r['role']}", "role": r["role"],
             "status": "ACTIVE" if ready else "BUILD",
             "ip": f"10.10.{group}.{r['host']}"} for r in SCENARIOS[key]["roles"]]


def console_url(server_name):
    return "/novnc/vnc_lite.html?path=novnc%2F%3Ftoken%3Dfake-" + server_name
