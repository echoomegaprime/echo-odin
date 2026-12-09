"""register_tasks.ps1 renders self-healing task definitions and, by default, changes nothing."""
import re
import shutil
import subprocess
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "register_tasks.ps1"
NS = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
SHELL = shutil.which("pwsh") or shutil.which("powershell")


def render(*extra):
    proc = subprocess.run(
        [SHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
         "-RuntimeDir", r"C:\odin runtime & co", "-PythonW", r"C:\Python\pythonw.exe", *extra],
        capture_output=True, text=True, timeout=120)
    return proc


def tasks_from(output):
    blocks = re.findall(r"^=== task (\S+) ===\n(.*?)\n=== end \1 ===$", output, re.S | re.M)
    return {name: ET.fromstring(xml) for name, xml in blocks}


@unittest.skipUnless(SHELL, "PowerShell is not installed")
class RegisterTasksPrintOnlyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proc = render()
        cls.tasks = tasks_from(cls.proc.stdout)

    def each(self):
        self.assertEqual(sorted(self.tasks), ["OdinApi", "OdinMonitor"], self.proc.stdout + self.proc.stderr)
        return self.tasks.items()

    def test_print_only_by_default(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stderr)
        self.assertIn("print-only: nothing was registered", self.proc.stdout)
        self.assertNotIn("registered OdinApi", self.proc.stdout)

    def test_both_tasks_are_rendered(self):
        self.assertEqual(sorted(self.tasks), ["OdinApi", "OdinMonitor"])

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
        expected = {"OdinApi": "start-odin-api_hidden.pyw", "OdinMonitor": "run_odin_monitor_hidden.pyw"}
        for name, task in self.each():
            exec_ = task.find("t:Actions/t:Exec", NS)
            self.assertEqual(exec_.findtext("t:Command", namespaces=NS), r"C:\Python\pythonw.exe")
            self.assertEqual(exec_.findtext("t:Arguments", namespaces=NS),
                             '"' + "C:\\odin runtime & co\\" + expected[name] + '"')
            self.assertEqual(exec_.findtext("t:WorkingDirectory", namespaces=NS), r"C:\odin runtime & co")

    def test_runs_as_the_interactive_user(self):
        for name, task in self.each():
            self.assertEqual(task.findtext("t:Principals/t:Principal/t:LogonType", namespaces=NS),
                             "InteractiveToken", name)

    def test_custom_interval_and_single_task(self):
        proc = render("-Task", "OdinMonitor", "-RepeatMinutes", "10")
        tasks = tasks_from(proc.stdout)
        self.assertEqual(list(tasks), ["OdinMonitor"])
        self.assertEqual(tasks["OdinMonitor"].findtext(
            "t:Triggers/t:TimeTrigger/t:Repetition/t:Interval", namespaces=NS), "PT10M")

    def test_apply_needs_a_backup_directory(self):
        proc = render("-Apply")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("-BackupDir", proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
