"""register_tasks.ps1 renders self-healing task definitions and, by default, changes nothing."""
import re
import shutil
import subprocess
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "register_tasks.ps1"
LIVE = HERE / "tasks"  # exported live definitions, as they ran on 2026-12-09
NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
SHELL = shutil.which("pwsh") or shutil.which("powershell")
ALL = ["GodsEyeView", "OdinApi", "OdinMonitor"]
RUNTIME = r"C:\odin runtime & co"
PYTHONW = r"C:\Python\pythonw.exe"
GEV_DIR = r"C:\gev & co"


def run_script(*args):
    return subprocess.run(
        [SHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT), *args],
        capture_output=True, text=True, timeout=120)


def render(*extra):
    return run_script("-RuntimeDir", RUNTIME, "-PythonW", PYTHONW, "-GevDir", GEV_DIR, *extra)


def tasks_from(output):
    blocks = re.findall(r"^=== task (\S+) ===\n(.*?)\n=== end \1 ===$", output, re.S | re.M)
    return {name: ET.fromstring(xml) for name, xml in blocks}


def action(task):
    exec_ = task.find("t:Actions/t:Exec", NS)
    return tuple(exec_.findtext("t:" + key, namespaces=NS) for key in ("Command", "Arguments", "WorkingDirectory"))


@unittest.skipUnless(SHELL, "PowerShell is not installed")
class RegisterTasksPrintOnlyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proc = render()
        cls.tasks = tasks_from(cls.proc.stdout)

    def each(self):
        self.assertEqual(sorted(self.tasks), ALL, self.proc.stdout + self.proc.stderr)
        return self.tasks.items()

    def test_print_only_by_default(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stderr)
        self.assertIn("print-only: nothing was registered", self.proc.stdout)
        self.assertNotIn("registered ", self.proc.stdout)

    def test_all_three_resident_tasks_are_rendered(self):
        self.assertEqual(sorted(self.tasks), ALL)

    def test_normal_priority(self):
        # Task Scheduler's default Priority 7 runs the process BelowNormal with low I/O and
        # memory priority; on a loaded host that stretched a 2 ms /status to 2-80 s.
        for name, task in self.each():
            self.assertEqual(task.findtext("t:Settings/t:Priority", namespaces=NS), "4", name)

    def test_no_execution_time_limit(self):
        for name, task in self.each():
            self.assertEqual(task.findtext("t:Settings/t:ExecutionTimeLimit", namespaces=NS), "PT0S", name)

    def test_restart_on_failure_and_ignore_new(self):
        for name, task in self.each():
            settings = task.find("t:Settings", NS)
            self.assertEqual(settings.findtext("t:MultipleInstancesPolicy", namespaces=NS), "IgnoreNew", name)
            self.assertGreaterEqual(int(settings.findtext("t:RestartOnFailure/t:Count", namespaces=NS)), 3)
            self.assertEqual(settings.findtext("t:RestartOnFailure/t:Interval", namespaces=NS), "PT1M")
            self.assertEqual(settings.findtext("t:DisallowStartIfOnBatteries", namespaces=NS), "false")
            self.assertEqual(settings.findtext("t:StopIfGoingOnBatteries", namespaces=NS), "false")

    def test_logon_plus_indefinite_repetition_trigger(self):
        for name, task in self.each():
            triggers = task.find("t:Triggers", NS)
            self.assertIsNotNone(triggers.find("t:LogonTrigger", NS), name)
            rep = triggers.find("t:TimeTrigger/t:Repetition", NS)
            self.assertIsNotNone(rep, name)
            self.assertEqual(rep.findtext("t:Interval", namespaces=NS), "PT5M")
            self.assertIsNone(rep.find("t:Duration", NS), "no Duration means repeat indefinitely")
            self.assertEqual(rep.findtext("t:StopAtDurationEnd", namespaces=NS), "false")

    def test_actions_point_at_the_launchers_with_escaped_paths(self):
        self.each()
        launchers = {"OdinApi": "start-odin-api_hidden.pyw", "OdinMonitor": "run_odin_monitor_hidden.pyw"}
        for name, launcher in launchers.items():
            self.assertEqual(action(self.tasks[name]),
                             (PYTHONW, '"' + RUNTIME + "\\" + launcher + '"', RUNTIME), name)
        self.assertEqual(action(self.tasks["GodsEyeView"]), (
            r"C:\Windows\System32\conhost.exe",
            '--headless "C:\\Windows\\System32\\cmd.exe" /c ""' + GEV_DIR + '\\gev-start.cmd""',
            None))

    def test_actions_reproduce_the_live_tasks_exactly(self):
        live = {name: ET.parse(LIVE / (name + ".xml")).getroot() for name in ALL}
        pythonw, _, runtime = action(live["OdinMonitor"])
        gev_dir = re.search(r'""(.*)\\gev-start\.cmd""', action(live["GodsEyeView"])[1]).group(1)
        proc = run_script("-RuntimeDir", runtime, "-PythonW", pythonw, "-GevDir", gev_dir)
        tasks = tasks_from(proc.stdout)
        self.assertEqual(sorted(tasks), ALL, proc.stderr)
        for name in ALL:
            self.assertEqual(action(tasks[name]), action(live[name]), name)
            # The live tasks still run at the default priority; the change ships with the deploy.
            self.assertIsNone(live[name].find("t:Settings/t:Priority", NS), name)

    def test_runs_as_the_interactive_user(self):
        for name, task in self.each():
            self.assertEqual(task.findtext("t:Principals/t:Principal/t:LogonType", namespaces=NS),
                             "InteractiveToken", name)

    def test_custom_interval_and_single_task(self):
        proc = render("-Task", "OdinMonitor", "-RepeatMinutes", "10")
        tasks = tasks_from(proc.stdout)
        self.assertEqual(list(tasks), ["OdinMonitor"], proc.stderr)
        self.assertEqual(tasks["OdinMonitor"].findtext(
            "t:Triggers/t:TimeTrigger/t:Repetition/t:Interval", namespaces=NS), "PT10M")

    def test_gods_eye_view_needs_its_directory(self):
        proc = run_script("-RuntimeDir", RUNTIME, "-PythonW", PYTHONW)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("-GevDir", proc.stdout + proc.stderr)
        odin_only = run_script("-RuntimeDir", RUNTIME, "-PythonW", PYTHONW, "-Task", "OdinApi,OdinMonitor")
        self.assertEqual(sorted(tasks_from(odin_only.stdout)), ["OdinApi", "OdinMonitor"], odin_only.stderr)

    def test_apply_needs_a_backup_directory(self):
        proc = render("-Apply")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("-BackupDir", proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
