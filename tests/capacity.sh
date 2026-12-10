#!/usr/bin/env bash
# Capacity step-up test. Run on PC1 in tmux with the kolla venv active:
#   bash ~/fyp-cyber-range/tests/capacity.sh 8
set -u
MAX=${1:-8}
REPO=~/fyp-cyber-range
OUT=$REPO/tests/results/capacity-$(date +%Y%m%d-%H%M)
mkdir -p "$OUT/sar"
CR="env OS_CLIENT_CONFIG_FILE=$HOME/cyberrange-clouds.yaml OS_CLOUD=cyberrange"
TPL=(arp-spoofing dos-attack recon-analysis)
KEY=(arp dos recon)
INV=~/kolla/inventory

echo "Checking portal-svc credentials..."
$CR openstack token issue -f value -c project_id >/dev/null || { echo "portal-svc login failed"; exit 1; }

snapshot() {
  {
    echo "===== after group $1 at $(date +%T) ====="
    openstack hypervisor list --long -f table
    ansible -i "$INV" compute -b -m shell -a "free -m; cat /proc/loadavg; echo oom_kills=\$(dmesg | grep -ci 'killed process')" 2>/dev/null | grep -v WARNING
  } >> "$OUT/nodes.txt"
}

echo "Starting sar on compute nodes..."
ansible -i "$INV" compute -b -B 3700 -P 0 -m shell -a "sar -u -r -S 5 720 > /tmp/sar-capacity.txt" >/dev/null 2>&1

snapshot 0
echo "group,stack,status,create_seconds" > "$OUT/deploy.csv"
for N in $(seq "${2:-1}" "$MAX"); do
  i=$(( (N - 1) % 3 ))
  name="g${N}-${KEY[$i]}"
  echo ">>> Deploying $name ..."
  t0=$(date +%s.%N)
  $CR openstack stack create --wait \
      -t "$REPO/scenarios/${TPL[$i]}/template.yaml" \
      --parameter group_id="$N" --parameter student_password="CapTest-$N-2026" \
      "$name" > "$OUT/$name.log" 2>&1
  t1=$(date +%s.%N)
  st=$($CR openstack stack show "$name" -f value -c stack_status 2>/dev/null)
  dur=$(awk "BEGIN{printf \"%.1f\", $t1 - $t0}")
  echo "$N,$name,$st,$dur" | tee -a "$OUT/deploy.csv"
  if [[ "$st" != "CREATE_COMPLETE" ]]; then
    echo "!!! $name did not complete: threshold reached"
    $CR openstack stack show "$name" -f value -c stack_status_reason >> "$OUT/failure.txt" 2>&1
    openstack server list --all-projects --name "$name" --long -f table >> "$OUT/failure.txt" 2>&1
    snapshot "$N"
    break
  fi
  echo "    waiting 90 s for VMs to boot ..."
  sleep 90
  snapshot "$N"
done

echo "Collecting sar logs ..."
ansible -i "$INV" compute -b -m fetch -a "src=/tmp/sar-capacity.txt dest=$OUT/sar/ flat=no" >/dev/null 2>&1
echo "Done. Results in $OUT"
cat "$OUT/deploy.csv"
