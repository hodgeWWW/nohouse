"""Writes NOTICES.txt: what the Windows build contains besides our own work, with the licence texts.

    python tools/notices.py > NOTICES.txt
"""
import json, pathlib, subprocess

meta = json.loads(subprocess.run(
    ["cargo", "metadata", "--format-version", "1", "--filter-platform", "x86_64-pc-windows-gnu"],
    capture_output=True, check=True).stdout)
pkgs = sorted((p for p in meta["packages"] if p["source"]), key=lambda p: p["name"])
print("NO HOUSE uses Unreal(R) Engine. Unreal(R) is a trademark or registered trademark of Epic Games, Inc. in the United States of America and elsewhere.")
print("Unreal(R) Engine, Copyright 1998 - 2026, Epic Games, Inc. All rights reserved.\n")
print("Fonts, under the SIL Open Font License 1.1: Barlow Condensed, Limelight, Monoton, Noto Sans CJK SC (a part of it).\n")
print("The voices were made with Supertonic by Supertone Inc. (OpenRAIL-M) through sherpa-onnx (Apache 2.0). Neither is part of the game.\n")
print("The rules, the deck and the network are built from these Rust packages:\n")
texts = {}
for p in pkgs:
    print(f"{p['name']} {p['version']}  |  {p['license']}  |  {p['repository'] or ''}")
    for f in sorted(pathlib.Path(p["manifest_path"]).parent.iterdir()):
        if f.is_file() and f.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE", "COPYRIGHT")):
            texts.setdefault(f.read_text(errors="replace").strip(), []).append(f"{p['name']} {p['version']}")
for t, who in texts.items():
    print("\n" + "=" * 78 + "\n" + ", ".join(who) + "\n" + "-" * 78 + "\n" + t)
