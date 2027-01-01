import json
import os
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from . import odin, archive
from .__main__ import guard, journal, execute
from .review import estimate, review


class Discovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = journal(":memory:")
        self.addCleanup(self.db.close)
        self.cat = self.root/"cat"
        self.sun = self.root/"sun"
        self.events = [[str(i), i*86400, 0,0,6] for i in range(750) if i%3==0]
        self.cat.write_text(json.dumps(dict(start=0,end=750*86400,events=self.events)))
        self.days = [dict(day=str(odin.date(1970,1,1)+i*odin.DAY), complete=True,
                          available_at=str(odin.date(1970,1,2)+i*odin.DAY)+"T00:04:00Z",
                          peak_w_m2=1e-5 if i%2 else 1e-6) for i in range(748)]
        self.sun.write_text(json.dumps(self.days))

    def test_holdout_replay(self):
        key,result = execute(self.db,odin,self.cat,self.sun)
        self.assertEqual(result["test_days"],383)
        self.assertEqual(execute(self.db,odin,self.cat,self.sun),(key,result))
        self.assertEqual(self.db.execute("select count(*) from runs").fetchone()[0],1)

    def test_alignment(self):
        data = odin.rows(odin.catalog(self.cat),odin.solar(self.sun))
        self.assertEqual(data[:2],[("1970-01-03",1,0,0),("1970-01-04",0,1,1)])

    def test_late_unknown_duplicate(self):
        for patch_row in (dict(available_at="1970-01-03T00:01:00Z"),dict(complete=False),
                          dict(peak_w_m2=float("nan")),dict(available_at="1970-01-02")):
            self.sun.write_text(json.dumps([{**self.days[0],**patch_row}]))
            with self.assertRaises(ValueError):
                odin.solar(self.sun)
        self.sun.write_text(json.dumps(self.days[:1]*2))
        with self.assertRaises(ValueError):
            odin.solar(self.sun)

    def test_no_overlap_or_gap(self):
        cat = odin.catalog(self.cat)
        with self.assertRaises(ValueError):
            odin.rows(cat,{})
        sun = odin.solar(self.sun)
        del sun[odin.date(1970,2,1)]
        with self.assertRaises(ValueError):
            odin.rows(cat,sun)

    def test_archive_hash(self):
        (self.root/next(iter(archive.FILES))).write_text("changed")
        with self.assertRaises(ValueError):
            archive.prepare(self.root)

    def test_no_quench(self):
        with self.assertRaises(PermissionError):
            guard("QUENCH.local")

    def test_cost(self):
        self.assertEqual(estimate(10000)["alternative_usd"]["grok-4.3"],37.5)
        with self.assertRaises(ValueError):
            estimate(-1)

    def test_muse(self):
        send = Mock(return_value={"message":{"content":"check clustering"}})
        self.assertEqual(review(self.db,"k","muse",{},send),"check clustering")
        self.assertEqual(send.call_args.args[1]["model"],"nexus-prime")

    def test_paid_default_closed(self):
        send = Mock()
        with patch.dict(os.environ,{},clear=True):
            with self.assertRaises(PermissionError):
                review(self.db,"k","grok-4.3",{},send)
        send.assert_not_called()

    def test_timeout_no_rebill(self):
        send = Mock(side_effect=TimeoutError)
        with patch.dict(os.environ,{"ECHO_APPROVED_XAI_RUN":"k","XAI_API_KEY":"fixture",
                                     "ECHO_XAI_LIMITS_CHECKED_AT":"0"}):
            with self.assertRaises(PermissionError):
                review(self.db,"k","grok-4.3",{},send)
            os.environ["ECHO_XAI_LIMITS_CHECKED_AT"]=str(time.time())
            with self.assertRaises(TimeoutError):
                review(self.db,"k","grok-4.3",{},send)
            with self.assertRaises(sqlite3.IntegrityError):
                review(self.db,"k","grok-4.3",{},send)
        send.assert_called_once()

    def test_excluded_days_never_reach_either_arm(self):
        cat=odin.catalog(self.cat)
        sun=odin.solar(self.sun)
        sun[odin.date(1971,4,1)] = None
        data=odin.rows(cat,sun)
        self.assertNotIn("1971-04-03",[r[0] for r in data])
        self.assertEqual(odin.evaluate(data)["test_days"],382)

    def test_archive_missing_peak_is_not_a_quiet_day(self):
        peaks = [1e-6]*1461
        peaks[1]=None
        self.sun.write_text(json.dumps(dict(hashes=archive.FILES,peaks=peaks)))
        self.assertIsNone(odin.solar(self.sun)[odin.date(2022,1,2)])

    def test_xai_success_uses_aggregate_only(self):
        send=Mock(return_value={"choices":[{"message":{"content":"audit"}}]})
        with patch.dict(os.environ,{"ECHO_APPROVED_XAI_RUN":"k","XAI_API_KEY":"fixture",
                                     "ECHO_XAI_LIMITS_CHECKED_AT":str(time.time())}):
            self.assertEqual(review(self.db,"k","grok-4.3",{"test_days":400},send),"audit")
        self.assertEqual(send.call_args.args[1]["max_tokens"],500)
        self.assertNotIn("fixture",str(send.call_args))
