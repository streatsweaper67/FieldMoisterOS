#!/usr/bin/env python3
"""Boot the built ISO in QEMU, log in on the serial console, and run checks.

    ./scripts/boot-test.py output/fieldmoisteros-*.iso [normal|forensic]

The kernel and initrd are extracted from the ISO and booted directly so the
serial console can be enabled without changing the shipped boot menus. The ISO
is attached as a CD-ROM, so live-boot mounts the real squashfs exactly as on
hardware. A blank virtio disk (/dev/vda) is attached for forensic-mode checks.

Uses KVM when /dev/kvm is writable, otherwise slow TCG emulation.
Writes the full serial transcript to boot-<mode>.log.
"""
import os
import re
import socket
import subprocess
import sys
import tempfile
import time

ISO = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
MODE = sys.argv[2] if len(sys.argv) > 2 else "normal"
KVM = os.access("/dev/kvm", os.W_OK)
TIMEOUT = int(os.environ.get("BOOT_TIMEOUT", 600 if KVM else 2400))
LOG = f"boot-{MODE}.log"
ANSI = re.compile(rb"\x1b(\[[0-9;?!]*[A-Za-z]|\][^\x07]*\x07|M|\[!p)")

# Commands run as the live user after login, and the output each must show.
CHECKS = [
    ("cat /etc/os-release | head -1", r'NAME="FieldMoisterOS"'),
    ("systemctl is-active ufw.service", r"^active"),
    ("sudo ufw status | head -1", r"Status: active"),
    ("systemctl is-enabled tor.service", r"disabled"),
    ("systemctl is-active sddm.service", r"^active"),
    ("id -nG | tr ' ' '\\n' | grep -x wireshark", r"^wireshark"),
    ("fmos info | head -2", r"FieldMoisterOS 0\.\d+\.\d+"),
    ("fmos module list | wc -l", r"^1\d$"),
]
if MODE == "forensic":
    CHECKS += [
        ("sudo blockdev --getro /dev/vda", r"^1$"),
        ("cat /run/fieldmoisteros-forensic", r"forensic mode"),
        ("systemctl is-active udisks2.service", r"inactive"),
        ("/sbin/swapon --show | wc -l", r"^0$"),
    ]
    APPEND_EXTRA = " fmos_forensic noswap"
elif MODE == "normal":
    CHECKS += [("sudo blockdev --getro /dev/vda", r"^0$")]
    APPEND_EXTRA = ""
else:
    sys.exit(f"unknown mode {MODE}")

work = tempfile.mkdtemp()
subprocess.run(["xorriso", "-osirrox", "on", "-indev", ISO,
                "-extract", "/live/vmlinuz", f"{work}/vmlinuz",
                "-extract", "/live/initrd.img", f"{work}/initrd.img"],
               check=True, capture_output=True)
subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", f"{work}/disk.qcow2", "2G"], check=True)
sock_path = f"{work}/serial.sock"

append = ("boot=live components hostname=fieldmoisteros console=ttyS0,115200 "
          "systemd.show_status=1" + APPEND_EXTRA)
accel = ["-accel", "kvm", "-cpu", "host"] if KVM else ["-accel", "tcg"]
qemu = subprocess.Popen(
    ["qemu-system-x86_64", *accel, "-m", "3072", "-smp", "2", "-display", "none",
     "-no-reboot", "-serial", f"unix:{sock_path},server=on,wait=on",
     "-kernel", f"{work}/vmlinuz", "-initrd", f"{work}/initrd.img", "-append", append,
     "-drive", f"file={ISO},media=cdrom,readonly=on",
     "-drive", f"file={work}/disk.qcow2,if=virtio,format=qcow2",
     "-nic", "user,model=virtio-net-pci"])
print(f"Booting {ISO} ({MODE}, {'kvm' if KVM else 'tcg'}, timeout {TIMEOUT}s)", flush=True)

for _ in range(100):
    if os.path.exists(sock_path):
        break
    time.sleep(0.1)
s = socket.socket(socket.AF_UNIX)
s.connect(sock_path)
s.settimeout(1)
deadline = time.time() + TIMEOUT
buf = b""
log = open(LOG, "wb")


def read_until(pattern, limit=None):
    """Read serial output until the regex matches the ANSI-stripped text."""
    global buf
    end = min(deadline, time.time() + limit) if limit else deadline
    while time.time() < end:
        try:
            chunk = s.recv(65536)
        except socket.timeout:
            chunk = b""
        if chunk:
            log.write(chunk)
            log.flush()
            buf += chunk
        clean = ANSI.sub(b"", buf).replace(b"\r", b"").decode("utf-8", "replace")
        m = re.search(pattern, clean, re.M)
        if m:
            out = clean[:m.end()]
            buf = b""
            return out
        if qemu.poll() is not None:
            break
    raise TimeoutError(f"timed out waiting for {pattern!r}")


def send(line):
    s.sendall(line.encode() + b"\n")


results, ok = [], True
try:
    read_until(r"fieldmoisteros login: *$")
    print(f"Reached login prompt after {int(TIMEOUT - (deadline - time.time()))}s", flush=True)
    send("user")
    read_until(r"Password: *$", 60)
    send("live")
    read_until(r"\$ *$", 120)
    send("export TERM=dumb PS1='FMOS$ '; stty -echo cols 200")
    read_until(r"FMOS\$ *$", 60)
    for i, (cmd, expect) in enumerate(CHECKS):
        send(f"{cmd}; echo __END{i}__")
        out = read_until(rf"^__END{i}__", 180)
        out = out.rsplit(f"__END{i}__", 1)[0]
        lines = [re.sub(r"^(FMOS\$ *)+", "", l) for l in out.splitlines()]
        out = "\n".join(l for l in lines if l.strip()).strip()
        passed = re.search(expect, out, re.M) is not None
        ok &= passed
        results.append((passed, cmd, out.splitlines()[-1] if out else ""))
except TimeoutError as e:
    ok = False
    results.append((False, "boot/login", str(e)))
finally:
    qemu.kill()
    log.close()

print(f"---- results ({MODE}) ----")
for passed, cmd, out in results:
    print(f"{'PASS' if passed else 'FAIL'}  {cmd:<45} {out[:90]}")
failed = re.findall(rb"\[FAILED\][^\r\n]*", ANSI.sub(b"", open(LOG, "rb").read()))
for f in sorted(set(failed)):
    print("WARN ", f.decode("utf-8", "replace"))
if not ok:
    tail = ANSI.sub(b"", open(LOG, "rb").read()).decode("utf-8", "replace").splitlines()[-40:]
    print("Boot test failed. Last 40 lines of the serial log:\n" + "\n".join(tail))
    sys.exit(1)
print(f"Boot test passed ({MODE}).")
