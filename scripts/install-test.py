#!/usr/bin/env python3
"""End-to-end offline install test: live ISO -> Calamares -> installed disk boots.

    ./scripts/install-test.py output/fieldmoisteros-*.iso [uefi|bios]

Phase 1 boots the live ISO in QEMU with networking disabled and runs the
shipped Calamares (the real /etc/calamares configuration and job sequence)
against a blank 20 GB virtual disk. Only a few test-only changes are made in
the live session before Calamares starts:

  * "Erase disk" is preselected on the Partitions page,
  * the Users page is replaced by a scripted job that creates a test user,
  * the installed system gets a serial console so phase 2 can log in,
  * the confirmation prompt and the Finished page are skipped.

The remaining pages (Welcome, Location, Keyboard, Partitions, Summary) are
driven with keyboard shortcuts sent through QMP, and screenshots of each step
are saved to install-shots-<mode>/.

Phase 2 boots the virtual disk on its own, through the installed GRUB (BIOS)
or the firmware boot entry Calamares created (UEFI), logs in as the test user
on the serial console and checks the installed system.

Needs qemu-system-x86, qemu-utils, xorriso, python3-yaml, and ovmf for UEFI.
Writes install-<mode>.log (live session) and installed-<mode>.log (installed
system) with the full serial transcripts.
"""
import base64
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

import yaml

ISO = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
MODE = sys.argv[2] if len(sys.argv) > 2 else "uefi"
if MODE not in ("uefi", "bios"):
    sys.exit(f"unknown mode {MODE}")
KVM = os.access("/dev/kvm", os.W_OK)
SLOW = 1 if KVM else 4
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS = os.path.join(REPO, "config/includes.chroot/etc/calamares/settings.conf")
SHOTS = os.path.abspath(f"install-shots-{MODE}")
ANSI = re.compile(rb"\x1b(\[[0-9;?!]*[A-Za-z]|\][^\x07]*\x07|M|\[!p|[()][0-9A-B])")
TEST_USER, TEST_PASS, TEST_HOST = "fmtest", "Fm0s-install-test", "fmos-installed"

OVMF_CODE = next((p for p in ("/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_CODE.fd")
                  if os.path.exists(p)), None)
OVMF_VARS = next((p for p in ("/usr/share/OVMF/OVMF_VARS_4M.fd", "/usr/share/OVMF/OVMF_VARS.fd")
                  if os.path.exists(p)), None)
if MODE == "uefi" and not (OVMF_CODE and OVMF_VARS):
    sys.exit("UEFI mode needs OVMF firmware (apt install ovmf)")

work = tempfile.mkdtemp()
shutil.rmtree(SHOTS, ignore_errors=True)
os.makedirs(SHOTS)
DISK = f"{work}/disk.qcow2"
VARS = f"{work}/OVMF_VARS.fd"
subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", DISK, "20G"], check=True)
if MODE == "uefi":
    shutil.copy(OVMF_VARS, VARS)
subprocess.run(["xorriso", "-osirrox", "on", "-indev", ISO,
                "-extract", "/live/vmlinuz", f"{work}/vmlinuz",
                "-extract", "/live/initrd.img", f"{work}/initrd.img"],
               check=True, capture_output=True)


# --------------------------------------------------------------------------
# Test-only Calamares configuration, derived from the shipped settings.conf
# --------------------------------------------------------------------------
def calamares_overrides():
    cfg = yaml.safe_load(open(SETTINGS))
    show, run = cfg["sequence"][0]["show"], cfg["sequence"][1]["exec"]
    show.remove("users")
    run[run.index("users")] = "shellprocess@fmostest_user"
    run.insert(run.index("bootloader-config"), "shellprocess@fmostest_serial")
    run.append("shellprocess@fmostest_done")
    cfg["sequence"] = cfg["sequence"][:2]          # no Finished page
    cfg["prompt-install"] = False
    cfg["quit-at-end"] = True
    cfg["instances"] = [{"id": i, "module": "shellprocess", "config": f"shellprocess-{i}.conf"}
                        for i in ("fmostest_user", "fmostest_serial", "fmostest_done")]
    files = {
        "settings.conf": cfg,
        "modules/partition.conf": {
            "efiSystemPartition": "/boot/efi",
            "userSwapChoices": ["none", "small", "file"],
            "initialPartitioningChoice": "erase",
            "initialSwapChoice": "none",
            "defaultFileSystemType": "ext4",
        },
        "modules/shellprocess-fmostest_user.conf": {"dontChroot": False, "timeout": 120, "script": [
            f"useradd -m -s /bin/bash -c 'FieldMoisterOS Test' "
            f"-G sudo,audio,video,plugdev,netdev,wireshark {TEST_USER}",
            f"sh -c 'echo {TEST_USER}:{TEST_PASS} | chpasswd'",
            f"sh -c 'echo {TEST_HOST} > /etc/hostname'",
            f"sh -c 'printf \"127.0.1.1\\t{TEST_HOST}\\n\" >> /etc/hosts'",
        ]},
        "modules/shellprocess-fmostest_serial.conf": {"dontChroot": False, "timeout": 60, "script": [
            "sed -i 's/^GRUB_CMDLINE_LINUX=.*/GRUB_CMDLINE_LINUX=\"console=tty0 console=ttyS0,115200\"/'"
            " /etc/default/grub",
        ]},
        "modules/shellprocess-fmostest_done.conf": {"dontChroot": True, "timeout": 30, "script": [
            "touch /tmp/fmos-install-done",
        ]},
    }
    lines = ["set -eu", "cd /etc/calamares"]
    for name, data in files.items():
        body = base64.b64encode(yaml.safe_dump(data, sort_keys=False).encode()).decode()
        lines.append(f"echo {body} | base64 -d > {name}")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# QEMU, serial console and QMP helpers
# --------------------------------------------------------------------------
class VM:
    """QEMU guest with a login console on ttyS0 and a log-only port on ttyS1."""

    def __init__(self, name, args, timeout):
        self.name = name
        self.log = open(f"{name}.log", "wb")
        self.deadline = time.time() + timeout
        self.buf = b""
        ser, ser2, qmp = f"{work}/{name}.serial", f"{work}/{name}.serial2", f"{work}/{name}.qmp"
        accel = ["-accel", "kvm", "-cpu", "host"] if KVM else ["-accel", "tcg"]
        fw = []
        if MODE == "uefi":
            fw = ["-drive", f"if=pflash,format=raw,readonly=on,file={OVMF_CODE}",
                  "-drive", f"if=pflash,format=raw,file={VARS}"]
        self.proc = subprocess.Popen(
            ["qemu-system-x86_64", "-machine", "q35", *accel, *fw, "-m", "4096", "-smp", "2",
             "-display", "none", "-vga", "std", "-no-reboot", "-nic", "none",
             "-device", "qemu-xhci", "-device", "usb-tablet",
             "-qmp", f"unix:{qmp},server=on,wait=off",
             "-serial", f"unix:{ser},server=on,wait=on",
             "-serial", f"unix:{ser2},server=on,wait=off",
             "-drive", f"file={DISK},if=virtio,format=qcow2", *args])
        for _ in range(200):
            if os.path.exists(ser):
                break
            time.sleep(0.1)
        self.s = socket.socket(socket.AF_UNIX)
        self.s.connect(ser)
        self.s.settimeout(1)
        for _ in range(200):                # created once ttyS0 is connected
            if os.path.exists(ser2):
                break
            time.sleep(0.1)
        s2 = socket.socket(socket.AF_UNIX)
        s2.connect(ser2)
        threading.Thread(target=self._drain, args=(s2, f"calamares-{MODE}.log" if
                         name.startswith("install-") else f"{name}-ttyS1.log"), daemon=True).start()
        self.q = socket.socket(socket.AF_UNIX)
        self.q.connect(qmp)
        self.qf = self.q.makefile("rw")
        self.qf.readline()
        self.qmp("qmp_capabilities")

    @staticmethod
    def _drain(sock, path):
        with open(path, "wb") as f:
            while True:
                try:
                    chunk = sock.recv(65536)
                except OSError:
                    return
                if not chunk:
                    return
                f.write(chunk)
                f.flush()

    def alive(self):
        return self.proc.poll() is None

    def pump(self, seconds):
        """Keep logging the console while waiting."""
        end = time.time() + seconds
        while time.time() < end and self.alive():
            try:
                chunk = self.s.recv(65536)
            except socket.timeout:
                continue
            self.log.write(chunk)
            self.log.flush()
            self.buf += chunk

    def qmp(self, cmd, **args):
        if not self.alive():
            raise TimeoutError(f"QEMU exited (code {self.proc.returncode}) - guest reset or crashed")
        self.qf.write(json.dumps({"execute": cmd, "arguments": args}) + "\n")
        self.qf.flush()
        while True:
            msg = json.loads(self.qf.readline())
            if "return" in msg or "error" in msg:
                return msg

    def keys(self, *names):
        self.qmp("send-key", keys=[{"type": "qcode", "data": n} for n in names])

    def click(self, x, y, w=1280, h=800):
        """Left-click at screen pixel (x, y) with the absolute USB tablet."""
        move = [{"type": "abs", "data": {"axis": "x", "value": x * 32767 // (w - 1)}},
                {"type": "abs", "data": {"axis": "y", "value": y * 32767 // (h - 1)}}]
        self.qmp("input-send-event", events=move)
        time.sleep(0.3)
        for down in (True, False):
            self.qmp("input-send-event", events=[{"type": "btn", "data": {"down": down, "button": "left"}}])
            time.sleep(0.15)

    def frame(self):
        """Grab the screen as (width, height, RGB bytes)."""
        path = f"{work}/frame.ppm"
        self.qmp("screendump", filename=path)
        data = open(path, "rb").read()
        magic, size, _maxval, px = data.split(b"\n", 3)
        w, h = map(int, size.split())
        return w, h, px

    def shot(self, label):
        path = f"{SHOTS}/{int(time.time())}-{label}.png"
        if "error" in self.qmp("screendump", filename=path, format="png"):
            self.qmp("screendump", filename=path[:-4] + ".ppm")

    def read_until(self, pattern, limit=None):
        end = min(self.deadline, time.time() + limit) if limit else self.deadline
        while time.time() < end:
            try:
                chunk = self.s.recv(65536)
            except socket.timeout:
                chunk = b""
            if chunk:
                self.log.write(chunk)
                self.log.flush()
                self.buf += chunk
            clean = ANSI.sub(b"", self.buf).replace(b"\r", b"").decode("utf-8", "replace")
            m = re.search(pattern, clean, re.M)
            if m:
                self.buf = b""
                return clean[:m.end()]
            if self.proc.poll() is not None:
                break
        raise TimeoutError(f"timed out waiting for {pattern!r}")

    def send(self, line):
        self.s.sendall(line.encode() + b"\n")

    def login(self, host, user, password):
        self.read_until(rf"{host} login: *$")
        self.send(user)
        self.read_until(r"Password: *$", 60)
        self.send(password)
        self.read_until(r"\$ *$", 120)
        self.send("export TERM=dumb PS1='FMOS$ '; stty -echo cols 250")
        self.read_until(r"FMOS\$ *$", 60)
        self.n = 0

    def run(self, cmd, limit=180):
        self.n += 1
        # Always start the end marker on a fresh line, whatever the command printed.
        self.send(f"{cmd}; printf '\\n__END%s__\\n' {self.n}")
        out = self.read_until(rf"^__END{self.n}__ *$", limit).rsplit(f"__END{self.n}__", 1)[0]
        lines = [re.sub(r"^(FMOS\$ *)+", "", l) for l in out.splitlines()]
        return "\n".join(l for l in lines if l.strip()).strip()

    def kill(self):
        if self.alive():
            self.pump(1)
        self.proc.kill()
        self.proc.wait()
        self.log.close()


def tail(name, n=60):
    text = ANSI.sub(b"", open(f"{name}.log", "rb").read()).decode("utf-8", "replace")
    return "\n".join(text.splitlines()[-n:])


def fail(msg, name):
    print(f"FAIL  {msg}\nLast lines of {name}.log:\n{tail(name)}")
    sys.exit(1)


# --------------------------------------------------------------------------
# Calamares screen model (window is 1024x620, centred, FieldMoisterOS branding)
# --------------------------------------------------------------------------
PAGES = ["welcome", "location", "keyboard", "partitions", "summary", "install"]
HIGHLIGHT = (0x12, 0x36, 0x5b)          # branding.desc SidebarBackgroundCurrent


SIDEBAR = (0x03, 0x09, 0x14)            # branding.desc SidebarBackground


def window_geometry(frame):
    """Find the Calamares window (left, top, bottom) from its sidebar colour.

    The window is 1024 px wide and normally 620 px tall, but grows downwards
    when a page (e.g. the UEFI Summary) needs more room, which moves the
    button row."""
    w, h, px = frame

    def is_sidebar(x, y):
        i = (y * w + x) * 3
        return sum(abs(a - b) for a, b in zip(px[i:i + 3], SIDEBAR)) < 12

    # Leftmost sidebar-coloured column over several rows (the install slideshow
    # uses the same dark colour, but always lies to the right of the sidebar).
    edges = [next((x for x in range(w // 2) if is_sidebar(x, y) and is_sidebar(x + 4, y)), w)
             for y in range(h // 4, 3 * h // 4, h // 16)]
    ox = min(edges) if min(edges) < w else (w - 1024) // 2
    col = ox + 4
    top = next((y for y in range(h) if is_sidebar(col, y)), (h - 620) // 2)
    bottom = next((y for y in range(h - 1, top, -1) if is_sidebar(col, y)), top + 619)
    return ox, top, bottom


def screen_state(frame):
    """Return (current sidebar page index or None, Next/Install button enabled, button centre)."""
    w, h, px = frame
    ox, oy, bottom = window_geometry(frame)

    def pixel(x, y):
        i = (y * w + x) * 3
        return tuple(px[i:i + 3])

    page = None
    for i in range(len(PAGES)):
        if sum(abs(a - b) for a, b in zip(pixel(ox + 12, oy + 99 + 39 * i), HIGHLIGHT)) < 30:
            page = i
    by = bottom - 19                    # button row centre
    dark = sum(1 for x in range(ox + 845, ox + 912) for y in range(by - 9, by + 9)
               if max(pixel(x, y)) < 90)
    return page, dark > 15, (ox + 880, by)


def drive_calamares(vm):
    """Click Next (Install on the Summary page) on each page, waiting on the screen."""
    for i, name in enumerate(PAGES[:-1]):
        end = time.time() + (900 if i == 0 else 300) * SLOW
        state = (None, False)
        while time.time() < end:
            state = screen_state(vm.frame())
            if state[:2] == (i, True):
                break
            vm.pump(3)
        else:
            vm.shot(f"stuck-{name}")
            vm.run("sudo tail -n 80 /root/.cache/calamares/session.log", 60)
            raise TimeoutError(f"Calamares {name} page not ready (screen state {state[:2]})")
        vm.pump(2)
        vm.shot(name)
        print(f"    {name} page ready", flush=True)
        frame = vm.frame()
        vm.click(*screen_state(frame)[2], frame[0], frame[1])          # Next / Install button
        end = time.time() + 60
        while time.time() < end and screen_state(vm.frame())[0] == i:
            vm.pump(2)
        if screen_state(vm.frame())[0] != i + 1:
            vm.shot(f"stuck-after-{name}")
            raise TimeoutError(f"Calamares did not leave the {name} page")


# --------------------------------------------------------------------------
# Phase 1: install from the live ISO
# --------------------------------------------------------------------------
print(f"Install test ({MODE}, {'kvm' if KVM else 'tcg'}, offline) using {ISO}", flush=True)
t0 = time.time()
live = VM(f"install-{MODE}", [
    "-kernel", f"{work}/vmlinuz", "-initrd", f"{work}/initrd.img",
    "-append", "boot=live components hostname=fieldmoisteros console=ttyS0,115200",
    "-drive", f"file={ISO},media=cdrom,readonly=on"], timeout=(3600 if KVM else 14400))
try:
    live.login("fieldmoisteros", "user", "live")
    print(f"  live session reached after {int(time.time() - t0)}s", flush=True)
    if MODE == "uefi" and "EFI" not in live.run("test -d /sys/firmware/efi && echo EFI"):
        fail("live session did not boot in UEFI mode", f"install-{MODE}")

    script = base64.b64encode(calamares_overrides().encode()).decode()
    live.run("rm -f /tmp/fmos-setup.b64")
    for i in range(0, len(script), 1000):
        live.run(f"echo {script[i:i + 1000]} >> /tmp/fmos-setup.b64")
    out = live.run("base64 -d /tmp/fmos-setup.b64 | sudo sh && echo SETUP_OK")
    if "SETUP_OK" not in out:
        fail(f"could not write test Calamares config: {out}", f"install-{MODE}")

    out = live.run("for i in $(seq 120); do pgrep -u user -x lxqt-session >/dev/null && "
                   "DISPLAY=:0 xhost >/dev/null 2>&1 && break; sleep 2; done; "
                   "DISPLAY=:0 xhost +si:localuser:root", 300)
    if "localuser" not in out:
        fail(f"desktop session not ready: {out}", f"install-{MODE}")
    live.run("DISPLAY=:0 xset s off -dpms s noblank")          # no screen blanking
    # Same steps as Debian's calamares-install-debian wrapper (the desktop launcher).
    # Calamares' debug log goes to the second serial port (calamares-<mode>.log).
    live.run("sudo mv /etc/fstab /etc/fstab.orig.calamares")
    live.run("sudo -b sh -c 'cd /root && DISPLAY=:0 calamares -D6 > /dev/ttyS1 2>&1;"
             " echo $? > /tmp/calamares.rc'")
    drive_calamares(live)
    print(f"  Calamares started installing after {int(time.time() - t0)}s", flush=True)

    status, last_shot = "", 0
    while time.time() < live.deadline:
        status = live.run("if [ -e /tmp/fmos-install-done ]; then echo ST=DONE; "
                          "elif [ -e /tmp/calamares.rc ]; then echo ST=EXIT$(cat /tmp/calamares.rc); "
                          "else echo ST=WAIT; fi")
        if "ST=WAIT" not in status:
            break
        if time.time() - last_shot > 120:
            live.shot("progress")
            last_shot = time.time()
        live.pump(20)
    live.shot("end")
    if "ST=DONE" not in status:
        live.run("sudo tail -n 150 /root/.cache/calamares/session.log", 60)
        fail(f"Calamares did not finish the install ({status or 'timeout'})", f"install-{MODE}")
    live.run("sudo cat /root/.cache/calamares/session.log", 120)  # keep the full log
    live.run("sync")
    print(f"  install finished after {int(time.time() - t0)}s", flush=True)
except (TimeoutError, OSError) as e:
    fail(str(e), f"install-{MODE}")
finally:
    live.kill()

# --------------------------------------------------------------------------
# Phase 2: boot the installed disk on its own and check it
# --------------------------------------------------------------------------
sudo = f"echo {TEST_PASS} | sudo -S -p ''"
CHECKS = [
    ("grep -m1 ^NAME= /etc/os-release", r'NAME="FieldMoisterOS"'),
    ("cat /proc/cmdline", r"root=UUID=(?!.*boot=live)"),
    ("findmnt -no FSTYPE /", r"^ext4$"),
    ("dpkg -l live-boot live-config calamares 2>/dev/null | grep -c ^ii", r"^0$"),
    ("dpkg --audit | wc -l", r"^0$"),
    (f"{sudo} id -u", r"^0$"),
    ("id -nG | tr ' ' '\\n' | grep -xE 'sudo|wireshark' | sort | tr '\\n' ' '", r"sudo wireshark"),
    ("systemctl is-active sddm.service", r"^active"),
    (f"{sudo} ufw status | head -1", r"Status: active"),
    ("systemctl is-enabled tor.service", r"disabled"),
    ("systemctl is-enabled fieldmoisteros-forensic-mode.service", r"enabled"),
    ("grep -h '^deb ' /etc/apt/sources.list | head -1", r"deb https://deb\.debian\.org/debian trixie "),
    ("ls /etc/apt/sources.list.d/ | grep -c live-media", r"^0$"),
    ("grep -c '^GRUB_DISABLE_OS_PROBER=false' /etc/default/grub", r"^1$"),
    ("ls /boot/initrd.img-* | wc -l", r"^[1-9]$"),
    ("fmos info | head -2", r"FieldMoisterOS 0\.\d+\.\d+"),
    ("systemctl list-units --failed --no-legend --plain | awk '{print $1}' | tr '\\n' ' '; echo FAILED_END",
     r"^FAILED_END$"),
]
if MODE == "uefi":
    CHECKS += [
        ("test -d /sys/firmware/efi && echo EFI", r"^EFI$"),
        ("dpkg -l grub-efi-amd64 grub-efi-amd64-signed shim-signed 2>/dev/null | grep -c ^ii", r"^3$"),
        (f"{sudo} find /boot/efi/EFI -iname 'shimx64.efi' | head -1", r"shimx64\.efi"),
        (f"{sudo} efibootmgr | grep -i fieldmoisteros", r"FieldMoisterOS"),
    ]
else:
    CHECKS += [("dpkg -l grub-pc 2>/dev/null | grep -c ^ii", r"^1$")]

t1 = time.time()
inst = VM(f"installed-{MODE}", ["-boot", "c"], timeout=(900 if KVM else 3600))
results, ok = [], True
try:
    inst.login(TEST_HOST, TEST_USER, TEST_PASS)
    print(f"  installed system reached login after {int(time.time() - t1)}s", flush=True)
    inst.run("sleep 10")                        # let sddm/ufw settle
    for cmd, expect in CHECKS:
        out = inst.run(cmd)
        passed = re.search(expect, out, re.M) is not None
        ok &= passed
        results.append((passed, cmd.replace(sudo, "sudo"), out.splitlines()[-1] if out else ""))
    inst.shot("installed-desktop")
except (TimeoutError, OSError) as e:
    ok = False
    results.append((False, "boot installed disk / login", str(e)))
finally:
    inst.kill()

print(f"---- installed system results ({MODE}) ----")
for passed, cmd, out in results:
    print(f"{'PASS' if passed else 'FAIL'}  {cmd[:60]:<60} {out[:80]}")
if not ok:
    print(f"Install test failed ({MODE}). Last lines of installed-{MODE}.log:\n{tail(f'installed-{MODE}')}")
    sys.exit(1)
print(f"Install test passed ({MODE}) in {int(time.time() - t0)}s.")
