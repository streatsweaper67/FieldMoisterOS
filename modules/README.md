# Optional modules

The base ISO stays small. Optional tool groups are plain package lists in
`config/includes.chroot/usr/share/fieldmoisteros/modules/` and are installed on
demand with `fmos module install <name>`:

| Module | Contents |
|---|---|
| `recon` | Network discovery, DNS, TLS, and asset inventory |
| `web-audit` | Web application assessment |
| `wireless-lab` | Wireless auditing (requires a compatible adapter) |
| `osint` | Public-source collection and metadata analysis |
| `forensics` | Evidence acquisition, filesystem analysis, hashing, timelines (Autopsy, plaso, Guymager, ewf-tools) |
| `privacy` | Tor Browser launcher, KeePassXC, OnionShare, mat2, Firejail, WireGuard |
| `developer` | Python, Rust, Go, Node.js, gdb, Podman |
| `audit` | Lynis, chkrootkit, rkhunter |
| `packet-analysis` | Wireshark GUI, tcpflow, ngrep |

To add a module, create `<name>.list` there: the first line is a `# description`
comment, then one Debian package per line. `scripts/validate.sh` (and CI) fails
if any package is not in Debian 13. Kali/Parrot repositories are not mixed into
the Debian base.
