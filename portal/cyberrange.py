"""OpenStack backend: deploy, inspect and reset scenario stacks.

Uses the restricted 'cyberrange' cloud (portal-svc user) from
~/.config/openstack/clouds.yaml. Set PORTAL_FAKE=1 to use an in-memory
fake for UI testing without OpenStack.
"""
import os
import re

from scenarios import SCENARIOS

BASE = os.path.dirname(os.path.abspath(__file__))
STACK_RE = re.compile(r"^g(\d+)-(%s)$" % "|".join(SCENARIOS))
TOKEN_RE = re.compile(r"token(?:=|%3D)([A-Za-z0-9-]+)")

_conn = None


def conn():
    global _conn
    if _conn is None:
        import openstack
        _conn = openstack.connect(cloud=os.environ.get("PORTAL_CLOUD", "cyberrange"))
    return _conn


def stack_name(group, key):
    return f"g{group}-{key}"


def all_stacks():
    """Return {group: {"key", "status", "created"}} for every scenario stack."""
    result = {}
    for s in conn().orchestration.stacks():
        m = STACK_RE.match(s.name or "")
        if m:
            result[int(m.group(1))] = {
                "key": m.group(2),
                "status": s.status,
                "created": s.created_at,
            }
    return result


def group_stack(group):
    return all_stacks().get(group)


def deploy(group, key, vm_password):
    template = os.path.join(BASE, SCENARIOS[key]["template"])
    # rollback=False keeps a failed stack visible so the lecturer can see and reset it
    conn().create_stack(stack_name(group, key), template_file=template,
                        wait=False, rollback=False,
                        group_id=str(group), student_password=vm_password)


def reset(group, key):
    conn().delete_stack(stack_name(group, key), wait=False)


def servers(group, key):
    prefix = stack_name(group, key) + "-"
    order = [r["role"] for r in SCENARIOS[key]["roles"]]
    found = []
    for s in conn().compute.servers():          # project holds only cyber-range VMs
        if not (s.name or "").startswith(prefix):
            continue
        ips = [a.get("addr") for net in (s.addresses or {}).values() for a in net]
        role = s.name[len(prefix):]
        found.append({"name": s.name, "role": role, "status": s.status,
                      "ip": ips[0] if ips else "-"})
    found.sort(key=lambda v: order.index(v["role"]) if v["role"] in order else 99)
    return found


def console_url(server_name):
    """Return a portal-relative noVNC URL; nginx relays /novnc/ to Nova's proxy."""
    c = conn().compute
    server = c.find_server(server_name, ignore_missing=False)
    console = c.create_server_remote_console(server, protocol="vnc", type="novnc")
    m = TOKEN_RE.search(console.url)
    if not m:
        raise RuntimeError("No console token in %r" % console.url)
    return "/novnc/vnc_lite.html?path=novnc%2F%3Ftoken%3D" + m.group(1)


if os.environ.get("PORTAL_FAKE") == "1":
    from fake_backend import *  # noqa: F401,F403  (overrides the functions above)
