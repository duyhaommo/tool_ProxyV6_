"""Windows Firewall cho nhom proxy mo ra mang LAN.

Khi 3proxy nghe tren 0.0.0.0, Windows Firewall mac dinh chan ket noi tu may khac. Neu luc
Windows hoi ma bam 'Cancel', Windows con tao san luat CHAN cho 3proxy.exe (luat chan luon
thang luat cho phep). Ham nay go cac luat CHAN do va them 1 luat cho phep, chi voi may trong
cung mang (LocalSubnet). Can quyen Administrator.
"""
from . import settings
from .ipv6 import _ps, _q

RULE_NAME = "V6Gate 3proxy (LAN)"


def allow_lan(exe: str) -> int:
    """Tra ve so luat CHAN cu da go."""
    if settings.dry_run():
        return 0
    script = f"""
$p = {_q(exe)}
$rules = @(Get-NetFirewallApplicationFilter -Program $p -ErrorAction SilentlyContinue |
           Get-NetFirewallRule -ErrorAction SilentlyContinue |
           Where-Object {{ $_.Direction -eq 'Inbound' -and $_.Action -eq 'Block' }})
$rules | Remove-NetFirewallRule -ErrorAction SilentlyContinue
if (-not (Get-NetFirewallRule -DisplayName {_q(RULE_NAME)} -ErrorAction SilentlyContinue)) {{
  New-NetFirewallRule -DisplayName {_q(RULE_NAME)} -Direction Inbound -Action Allow -Program $p `
    -RemoteAddress LocalSubnet -Profile Any | Out-Null
}}
"$($rules.Count)"
"""
    out = _ps(script).strip().splitlines()
    try:
        return int(out[-1]) if out else 0
    except ValueError:
        return 0
