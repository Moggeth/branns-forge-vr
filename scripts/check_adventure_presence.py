"""Run the offline Adventure character, reward and interface checks against one imported Godot project."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
PREVIEW = "--world-builder-preview --experimental-fuel-combat"
ALL_ZONES = PREVIEW + " --orchard-planet-preview"
MAIN = {
    "desktop_hero": "--desktop-hero-check",
    "desktop_focus": "--desktop-focus-check",
    "expedition": "--expedition-check",
    "planet": "--orchard-planet-check",
    "guardian": "--guardian-check",
    "workshop": "--workshop-check",
    "hand_art": "--hand-art-check",
}
CASES = dict.fromkeys((
    "stride", "worker_boot", "presence", "reward", "folio", "god_role_workers",
    "mining_pickup", "foot_contact", "golem", "guardian_foot_placement", "orchard_planet_motion",
), "")
CASES.update(dict.fromkeys(("grip_pose", "enemy_motion", "fairy_trails", "discoveries", "foot_contact_scene"), PREVIEW))
CASES.update(dict.fromkeys(("travel_navigation", "supplies_toolbelt", "world_builder_panel", "dual_view", "world_reset",
                            "world_builder_ents", "mining_update", "actor_timing"), "--world-builder-check"))
CASES.update(presence_scene=ALL_ZONES, zone_craft=ALL_ZONES, god_role_live="--orchard-planet-preview")
CASES.update(MAIN)
MARKERS = {
    "desktop_hero": "DESKTOP_HERO_INTEGRATION_RESULT",
    "desktop_focus": "DESKTOP_FOCUS_INPUT_RESULT",
    "world_builder_panel": "COMMAND_PANEL_RESULT",
    "planet": "ORCHARD_PLANET_INTEGRATION_RESULT",
    "mining_pickup": "MINING_PICKUP_CHECKS PASS",
    "workshop": "WORKSHOP_ISOLATED_CHECK",
    "golem": "GOLEM_CHECKS_PASS",
    "guardian_foot_placement": "GUARDIAN_FOOT_PLACEMENT_PASS",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    bundled = ROOT / "tools/godot/Godot_v4.7.2-stable_win64_console.exe"
    parser.add_argument("--godot", default=str(bundled) if bundled.is_file() else "godot")
    parser.add_argument("--project", type=Path, default=ROOT / "godot")
    parser.add_argument("cases", nargs="*", help="Case names, defaults to all checks")
    args = parser.parse_args()
    engine = shutil.which(args.godot)
    project = args.project.resolve()
    if not engine or not (project / "project.godot").is_file():
        parser.error("Check --godot and --project. Both the executable and the project must exist.")
    cases = list(dict.fromkeys(args.cases or CASES))
    if not set(cases).issubset(CASES):
        parser.error("Supported checks are " + ", ".join(CASES))
    start = time.monotonic()
    folder = ROOT / "logs" / datetime.now().strftime("presence-%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    print(folder, flush=True)

    def run(name):
        cmd = [engine, "--headless", "--xr-mode", "off", "--audio-driver", "Dummy",
               "--path", str(project), "--log-file", str(folder / (name + ".log"))]
        if name not in MAIN:
            cmd.extend(["--script", "res://" + name + "_checks.gd"])
        cmd.extend(["--quit-after", "2400", "--", *CASES[name].split()])
        before = time.monotonic()
        output = folder / (name + ".txt")
        with output.open("wb") as stream:
            try:
                code = subprocess.run(cmd, stdout=stream, stderr=subprocess.STDOUT, timeout=180).returncode
            except subprocess.TimeoutExpired:
                stream.write(b"\nERROR: Exceeded the 180 second time limit.\n")
                code = -1
        lines = output.read_text(encoding="utf8", errors="replace").splitlines()
        marker = MARKERS.get(name, name.upper() + "_RESULT")
        result = next((line for line in lines if line.startswith(marker)), "")
        errors = [line for line in lines if "ERROR:" in line or "SHADER ERROR" in line]
        ok = code == 0 and bool(result) and not errors
        seconds = round(time.monotonic() - before, 3)
        print("PASS" if ok else "FAIL", name, seconds, flush=True)
        return dict(name=name, passed=ok, seconds=seconds, exit_code=code, result=result, errors=errors)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, cases))
    elapsed = round(time.monotonic() - start, 3)
    report = dict(engine=engine, project=str(project), elapsed_seconds=elapsed, results=results)
    (folder / "results.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    passed = sum(r["passed"] for r in results)
    print(f"{passed}/{len(cases)} passed in {elapsed} seconds")
    return int(passed != len(cases))


if __name__ == "__main__":
    raise SystemExit(main())
