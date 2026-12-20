#!/usr/bin/env bash
# Opens Chess Coach to phones on your home Wi-Fi, for Windows with WSL.
#   tools/phone.sh               set it up (Windows asks for permission once)
#   tools/phone.sh --port 9000   the same, when the app runs on another port
#   tools/phone.sh --yes         do not ask whether this is your home network
#   tools/phone.sh --off         undo it
set -euo pipefail

phone_port=8080
app_port=8000
off="" yes=""
while [ $# -gt 0 ]; do
  case "$1" in
    --off) off=1 ;;
    --yes) yes=1 ;;
    --port) app_port="${2:-}"; [ $# -gt 1 ] && shift ;;
    *) sed -n '2,6s/^# \{0,1\}//p' "$0"; exit 1 ;;
  esac
  shift
done
[[ "$app_port" =~ ^[0-9]+$ ]] || { echo "--port needs a number, such as --port 9000"; exit 1; }
command -v powershell.exe > /dev/null || { echo "This is for Windows with WSL. On a Mac or Linux, start the app with ./run.sh --host 0.0.0.0 and it prints the address for your phone."; exit 1; }

# Remembers a network this script marked as private, so --off can put it back.
marked="$(cd "$(dirname "$0")/.." && pwd)/data/phone-network"
cd /mnt/c

ps() { powershell.exe -NoProfile -Command "$1" | tr -d '\r'; }
answers() { [[ "$(curl.exe -s -m 5 "$1" | tr -d '\r')" == *"<title>Chess Coach</title>"* ]]; }

# Runs the PowerShell lines on stdin as administrator. Fails if permission is refused.
as_admin() {
  local code
  code="$(iconv -t UTF-16LE | base64 -w0)"
  echo "Windows will ask for permission. Click Yes."
  ps "try { Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList '-NoProfile -EncodedCommand $code' -ErrorAction Stop } catch { exit 1 }" && return
  echo "Permission was not given, so nothing changed."
  return 1
}

index="" address="" category="" network=""
{ read -r index; read -r address; read -r category; read -r network; } < <(ps '
  $c = Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway } | Select-Object -First 1
  if ($c) {
    $p = Get-NetConnectionProfile -InterfaceIndex $c.InterfaceIndex
    $c.InterfaceIndex; @($c.IPv4Address)[0].IPAddress; "$($p.NetworkCategory)"; $p.Name
  }') || true

if [ -n "$off" ]; then
  restore="" was=""
  [ -f "$marked" ] && was="$(cat "$marked")"
  [ -n "$was" ] && [ "$was" = "$network" ] && restore="Set-NetConnectionProfile -InterfaceIndex $index -NetworkCategory Public"
  as_admin <<PS || exit 1
netsh interface portproxy delete v4tov4 listenaddress=0.0.0.0 listenport=$phone_port
Remove-NetFirewallRule -DisplayName "Chess Coach" -ErrorAction SilentlyContinue
$restore
PS
  if netsh.exe interface portproxy show v4tov4 | grep -E "^0\.0\.0\.0 +$phone_port " > /dev/null; then
    echo "Something went wrong: port $phone_port is still open."
    exit 1
  fi
  echo "Phone access is off."
  if [ -n "$restore" ]; then
    : > "$marked"
    echo "\"$network\" is marked as a public network again, as it was before."
  elif [ -n "$was" ]; then
    echo "\"$was\" is still marked as private. Run this again while connected to it to change that."
  fi
  exit
fi

[ -n "$address" ] || { echo "This computer is not connected to a network."; exit 1; }
answers "http://127.0.0.1:$app_port/" || { echo "Chess Coach is not running on port $app_port. Start it first, or add --port if it uses another one."; exit 1; }

private=""
if [ "$category" = "Public" ]; then
  if [ -z "$yes" ]; then
    echo "You are connected to \"$network\". To let your phone in, Windows has to treat it as a private network."
    echo "Only do this at home, never in a hotel or café: the app has no login."
    read -r -p "Is \"$network\" your home network? [y/N] " reply || reply=""
    [[ "$reply" =~ ^[Yy] ]] || { echo; echo "Nothing changed. If it is your home network, answer y or add --yes."; exit 1; }
  fi
  private="Set-NetConnectionProfile -InterfaceIndex $index -NetworkCategory Private"
elif [ "$category" != "Private" ]; then
  echo "\"$network\" is managed by an organization, so this only works on your home network."
  exit 1
fi

# The port on this computer leads to the app inside WSL. The firewall lets in only
# devices on the same network, and only while that network is marked as private.
as_admin <<PS || exit 1
netsh interface portproxy add v4tov4 listenaddress=0.0.0.0 listenport=$phone_port connectaddress=127.0.0.1 connectport=$app_port
$private
Remove-NetFirewallRule -DisplayName "Chess Coach" -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName "Chess Coach" -Direction Inbound -Protocol TCP -LocalPort $phone_port -Action Allow -Profile Private -RemoteAddress LocalSubnet
PS
[ -z "$private" ] || { mkdir -p "$(dirname "$marked")"; printf '%s\n' "$network" > "$marked"; }

if answers "http://$address:$phone_port/"; then
  echo "Ready. On your phone, connected to the same Wi-Fi, open:  http://$address:$phone_port"
else
  echo "Something went wrong: http://$address:$phone_port does not answer. Another program may be using port $phone_port."
  exit 1
fi
