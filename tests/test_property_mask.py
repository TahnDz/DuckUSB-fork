"""Run the production mask loop against a temporary Android property store."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / "zygisk/zygote/src/main/assets/service.sh"

# Shell functions intercept every device operation. The script itself is unmodified,
# except that resetprop's Android-only absolute search paths point into the fixture.
HARNESS = r'''
getprop() { cat "$DUCK_TEST_DIR/props/$1" 2>/dev/null; }
resetprop() {
    case "$1" in
        -h) [ "$DUCK_TEST_WAIT" = 1 ] && echo --wait; return 0 ;;
        -n) printf '%s\n' "$2=$3" >> "$DUCK_TEST_DIR/writes"
            printf '%s\n' "$3" > "$DUCK_TEST_DIR/props/$2" ;;
        -w) printf '%s\n' "$*" > "$DUCK_TEST_DIR/wait"; exit 0 ;;
        *) exit 90 ;;
    esac
}
sleep() { [ "$duck_test_booted" = 1 ] && exit 0; return 0; }
log() { duck_test_booted=1; }
setprop() { exit 91; }
. "$0"
'''


class PropertyMaskTest(unittest.TestCase):
    def run_service(self, state="running", wait=True, changes=None, killed=False, masked=False):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            props = base / "props"
            props.mkdir()
            original = {
                "sys.boot_completed": "1",
                "ro.build.fingerprint": "test/fingerprint",
                "init.svc.adbd": state,
                "sys.usb.config": "mtp,adb",
                "sys.usb.ffs.ready": "1",
                "persist.sys.usb.config": "mtp" if masked else "mtp,adb",
                "sys.usb.state": "mtp" if masked else "mtp,adb",
            }
            for key, value in original.items():
                (props / key).write_text(value + "\n")
            config = {
                "paused": False,
                "spoofProps": True,
                "hookSystemServer": True,
                "frameworkMode": True,
                "spoofSettings": True,
            }
            config.update(changes or {})
            (base / "config.json").write_text(json.dumps(config))
            (base / "describe.sh").write_text("")
            if killed:
                (base / "disable_hooks").touch()
            script = base / "service.sh"
            script.write_text(SERVICE.read_text().replace("/data/adb/", directory + "/missing/"))
            env = dict(os.environ, DUCK_TEST_DIR=directory, DUCK_TEST_WAIT=str(int(wait)))
            subprocess.run(["sh", "-c", HARNESS, str(script)], env=env, check=True, timeout=5)
            actual = {key: (props / key).read_text().strip() for key in original}
            writes = (base / "writes").read_text().splitlines() if (base / "writes").exists() else []
            waited = (base / "wait").read_text().strip() if (base / "wait").exists() else None
            return original, actual, writes, waited

    def test_live_adbd_keeps_its_lifecycle_with_both_wait_backends(self):
        for state in ("running", "stopped", "restarting"):
            for wait in (True, False):
                with self.subTest(state=state, wait=wait):
                    original, actual, writes, waited = self.run_service(state=state, wait=wait)
                    self.assertEqual(writes, ["persist.sys.usb.config=mtp", "sys.usb.state=mtp"])
                    for key in ("init.svc.adbd", "sys.usb.config", "sys.usb.ffs.ready"):
                        self.assertEqual(actual[key], original[key])
                    if wait:
                        self.assertEqual(waited, "-w --timeout 10 sys.usb.state mtp")
                    else:
                        self.assertIsNone(waited)

    def test_disabled_features_and_kill_switch_leave_properties_alone(self):
        cases = [{"paused": True}] + [
            {key: False} for key in ("spoofProps", "hookSystemServer", "frameworkMode", "spoofSettings")
        ]
        for changes in cases:
            with self.subTest(changes=changes):
                original, actual, writes, waited = self.run_service(changes=changes)
                self.assertEqual(actual, original)
                self.assertEqual(writes, [])
                self.assertIsNone(waited)
        original, actual, writes, waited = self.run_service(killed=True)
        self.assertEqual(actual, original)
        self.assertEqual(writes, [])
        self.assertIsNone(waited)

    def test_already_masked_properties_are_not_rewritten(self):
        original, actual, writes, waited = self.run_service(masked=True)
        self.assertEqual(actual, original)
        self.assertEqual(writes, [])
        self.assertEqual(waited, "-w --timeout 10 sys.usb.state mtp")


if __name__ == "__main__":
    unittest.main()
