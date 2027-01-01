"""ECHO Autonomous Scientific Discovery Engine. Single worker, no daemon."""
import argparse
import hashlib
import json
import os
import resource
import socket
import sqlite3
from pathlib import Path
from . import odin
from .review import estimate, review

MISSIONS = {odin.MISSION: odin}


def journal(path):
    db = sqlite3.connect(path)
    db.executescript("""
    create table if not exists runs(id text primary key, manifest text, result text);
    create table if not exists reviews(run text,provider text,status text,receipt text,
        primary key(run,provider));
    """)
    return db


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def execute(db, mission, catalog, solar):
    manifest = dict(mission=mission.MISSION, protocol=mission.PROTOCOL,
                    code=digest(mission.__file__), catalog=digest(catalog), solar=digest(solar))
    encoded = json.dumps(manifest, sort_keys=True)
    key = hashlib.sha256(encoded.encode()).hexdigest()
    cached = db.execute("select result from runs where id=?", (key,)).fetchone()
    if cached:
        return key, json.loads(cached[0])
    exposure = mission.solar(solar)
    data = mission.rows(mission.catalog(catalog), exposure)
    result = mission.evaluate(data)
    result["excluded_solar_days"] = sum(x is None for x in exposure.values())
    if digest(catalog)!=manifest["catalog"] or digest(solar)!=manifest["solar"]:
        raise ValueError("inputs changed during run")
    with db:
        db.execute("insert or ignore into runs values (?,?,?)", (key,encoded,json.dumps(result)))
    return key, result


def guard(host):
    if host.lower().split(".")[0] != "forge":
        raise PermissionError("FORGE only. No fallback worker.")
    os.nice(15)
    for kind, limit in [(resource.RLIMIT_CPU, 60), (resource.RLIMIT_AS, 512*1024**2)]:
        _, hard = resource.getrlimit(kind)
        resource.setrlimit(kind,(limit if hard==-1 else min(limit,hard),hard))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["plan","inspect","run","review"],nargs="?",default="plan")
    p.add_argument("--mission",choices=MISSIONS,default=odin.MISSION)
    p.add_argument("--calls",type=int,default=1)
    p.add_argument("--catalog",type=Path,default=Path.home()/"odinthor/prospect/training.json")
    p.add_argument("--snapshots",type=Path,default=Path.home()/"odinthor/prospect/snapshots")
    p.add_argument("--solar",type=Path)
    p.add_argument("--id")
    p.add_argument("--provider",choices=["muse","grok-4.3"])
    args = p.parse_args()
    m = MISSIONS[args.mission]
    if args.action=="plan":
        return dict(mission=m.MISSION, mode="offline", workers=1, cloud_default_usd=0,
                    alternatives=estimate(args.calls))
    guard(socket.gethostname())
    if args.action=="inspect":
        a,b,c = m.catalog(args.catalog)
        info = m.inspect_archive(args.snapshots)
        return dict(catalog_start=str(a), end_exclusive=str(b), M6_events=sum(c.values()),
                    snapshots=info, scoring="requires separately validated aligned daily GOES data")
    os.umask(0o077)
    state = Path.home()/".local/state/echo-discovery"
    state.mkdir(parents=True, exist_ok=True)
    import fcntl
    with (state/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        db = journal(state/"runs.sqlite")
        if args.action=="review":
            if not args.id or not args.provider:
                p.error("review requires --id and --provider")
            row = db.execute("select result from runs where id=?", (args.id,)).fetchone()
            if not row:
                p.error("no completed run")
            return dict(advisory=review(db,args.id,args.provider,json.loads(row[0])))
        if not args.solar:
            p.error("validated daily --solar file required")
        key, result = execute(db,m,args.catalog,args.solar)
        return dict(id=key, result=result)


if __name__=="__main__":
    print(json.dumps(main(), indent=2))
