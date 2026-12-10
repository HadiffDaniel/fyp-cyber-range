#!/usr/bin/env bash
# Delete every group stack (gN-*) and time each delete.
CR="env OS_CLIENT_CONFIG_FILE=$HOME/cyberrange-clouds.yaml OS_CLOUD=cyberrange"
for s in $($CR openstack stack list -f value -c "Stack Name" | grep -E '^g[0-9]+-'); do
  t0=$(date +%s.%N)
  $CR openstack stack delete -y --wait "$s" >/dev/null 2>&1
  t1=$(date +%s.%N)
  echo "deleted $s in $(awk "BEGIN{printf \"%.1f\", $t1 - $t0}") s"
done
echo "Remaining stacks:"
$CR openstack stack list
