"""Local inventory. Deliberately omit serial numbers and network addresses."""

import csv
import ctypes
import json
import os
import platform
import re
import subprocess
from pathlib import Path

WINDOWS = os.name == "nt"
GIB = 1024**3


def query(args, timeout=6):
    return subprocess.run(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=timeout,
        check=True,
        encoding="utf-8",
        errors="replace",
        creationflags=0x08000000 if WINDOWS else 0,
    ).stdout.strip()


def optional(fn, default=None):
    try:
        return fn()
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        AttributeError,
        StopIteration,
        csv.Error,
    ):
        return default


def read(path):
    return optional(
        lambda: Path(path).read_text(encoding="utf-8", errors="replace").strip(), ""
    )


def clean(*parts):
    return " ".join(
        str(v).strip()
        for v in parts
        if v
        and str(v).strip().lower()
        not in ("unknown", "default string", "to be filled by o.e.m.", "none")
    )


def size(n):
    return f"{int(n) / GIB:.1f} GiB" if n else ""


WIN_QUERY = r"""
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$ErrorActionPreference = 'SilentlyContinue'
[ordered]@{
 cpu=@(Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors)
 board=@(Get-CimInstance Win32_BaseBoard | Select-Object Manufacturer,Product)
 ram=@(Get-CimInstance Win32_PhysicalMemory | Select-Object Manufacturer,PartNumber,Capacity,ConfiguredClockSpeed)
 disks=@(Get-PhysicalDisk | Select-Object FriendlyName,Size,@{n='Bus';e={[string]$_.BusType}})
 fallback=@(Get-CimInstance Win32_DiskDrive | Select-Object @{n='FriendlyName';e={$_.Model}},Size)
 gpu=@(Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion)
 bios=@(Get-CimInstance Win32_BIOS | Select-Object SMBIOSBIOSVersion)
 os=@(Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version)
} | ConvertTo-Json -Depth 4 -Compress
"""


def windows_inventory(data):
    def values(key, *fields):
        return [clean(*(row.get(f) for f in fields)) for row in data.get(key) or []]

    rows = [
        (
            "İşlemci",
            clean(
                c.get("Name"),
                "·",
                c.get("NumberOfCores"),
                "C",
                c.get("NumberOfLogicalProcessors"),
                "T",
            ),
        )
        for c in data.get("cpu") or []
    ]
    for label, key, fields in [
        ("Anakart", "board", ["Manufacturer", "Product"]),
        ("Ekran kartı", "gpu", ["Name", "DriverVersion"]),
        ("BIOS", "bios", ["SMBIOSBIOSVersion"]),
        ("İşletim sistemi", "os", ["Caption", "Version"]),
    ]:
        rows.extend((label, v) for v in values(key, *fields) if v)
    for m in data.get("ram") or []:
        speed = m.get("ConfiguredClockSpeed")
        rows.append(
            (
                "Bellek",
                clean(
                    m.get("Manufacturer"),
                    m.get("PartNumber"),
                    size(m.get("Capacity")),
                    f"{speed} MHz" if speed else "",
                ),
            )
        )
    for d in data.get("disks") or data.get("fallback") or []:
        rows.append(
            (
                "Depolama",
                clean(d.get("FriendlyName"), d.get("Bus"), size(d.get("Size"))),
            )
        )
    return rows


def linux_inventory():
    cpu = next(
        (
            l.split(":", 1)[1].strip()
            for l in read("/proc/cpuinfo").splitlines()
            if l.startswith("model name") and ":" in l
        ),
        platform.machine(),
    )
    dmi = "/sys/class/dmi/id/"
    rows = [
        ("İşlemci", clean(cpu, "·", os.cpu_count(), "T")),
        ("Anakart", clean(read(dmi + "board_vendor"), read(dmi + "board_name"))),
        ("BIOS", read(dmi + "bios_version")),
        ("İşletim sistemi", clean(platform.system(), platform.release())),
    ]
    devices = optional(
        lambda: json.loads(query(["lsblk", "-Jbd", "-o", "NAME,TYPE,MODEL,SIZE,TRAN"]))[
            "blockdevices"
        ],
        [],
    )
    for d in devices:
        if d.get("type") == "disk":
            rows.append(
                (
                    "Depolama",
                    clean(
                        d.get("model") or d["name"], d.get("tran"), size(d.get("size"))
                    ),
                )
            )
    pci = optional(lambda: query(["lspci"]), "")
    for line in pci.splitlines():
        if re.search(r"(VGA compatible|3D|Display) controller:", line):
            rows.append(("Ekran kartı", line.split("controller:", 1)[1].strip()))
    return [(k, v) for k, v in rows if v]


def inventory():
    if WINDOWS:
        rows = optional(
            lambda: windows_inventory(
                json.loads(
                    query(
                        [
                            "powershell.exe",
                            "-NoProfile",
                            "-NonInteractive",
                            "-Command",
                            WIN_QUERY,
                        ],
                        timeout=25,
                    )
                )
            ),
            [],
        )
    else:
        rows = optional(linux_inventory, [])
    if not rows:
        rows = [
            ("İşletim sistemi", platform.system()),
            ("İşlemci", platform.processor()),
        ]
    mem = optional(memory)
    if mem:
        rows.append(("Toplam RAM", size(mem[0])))
    return rows


def memory():
    if WINDOWS:

        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
                (name, ctypes.c_uint64)
                for name in (
                    "total",
                    "available",
                    "page",
                    "freepage",
                    "virtual",
                    "freevirtual",
                    "extra",
                )
            ]

        info = Status()
        info.length = ctypes.sizeof(info)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
            raise OSError("memory")
        return info.total, info.available
    fields = {
        v[0]: int(v[1]) * 1024
        for line in read("/proc/meminfo").splitlines()
        if (v := line.split()) and v[0] in ("MemTotal:", "MemAvailable:")
    }
    return fields["MemTotal:"], fields["MemAvailable:"]


def ticks():
    if WINDOWS:
        idle, kernel, user = (ctypes.c_uint64() for _ in range(3))
        if not ctypes.windll.kernel32.GetSystemTimes(
            ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)
        ):
            raise OSError("cpu")
        return kernel.value + user.value, idle.value
    counters = list(map(int, read("/proc/stat").splitlines()[0].split()[1:9]))
    return sum(counters), counters[3] + counters[4]


def cpu_load(before, after):
    if before and after:
        total, idle = after[0] - before[0], after[1] - before[1]
        if total > 0 and 0 <= idle <= total:
            return round(100 * (total - idle) / total, 1)


def parse_cards(raw):
    result = []
    for row in csv.reader(raw.splitlines(), skipinitialspace=True):
        if len(row) != 9:
            continue
        index, name, driver, *nums = row
        if not index.isdigit():
            continue
        card = dict(index=int(index), name=name, driver=driver)
        for key, value in zip(("load", "free", "total", "temp", "power", "fan"), nums):
            card[key] = float(value) if re.fullmatch(r"\d+(?:\.\d+)?", value) else None
        if (
            card["load"] is not None
            and card["load"] > 100
            or card["temp"] is not None
            and card["temp"] > 150
            or card["total"] == 0
            or None not in (card["free"], card["total"])
            and card["free"] > card["total"]
        ):
            continue
        result.append(card)
    return result


def cards():
    return parse_cards(
        query(
            [
                "nvidia-smi",
                "--query-gpu=index,name,driver_version,"
                "utilization.gpu,memory.free,memory.total,temperature.gpu,"
                "power.draw,fan.speed",
                "--format=csv,noheader,nounits",
            ]
        )
    )
