"""Single writer across manual and scheduled checks. Each feed publishes independently."""

import argparse
import fcntl
import json
import os
import time
import traceback
from datetime import datetime, timedelta, timezone

from pipelines import customs, refresh, revisions, tariff
from pipelines.refresh import DATA, atomic, now, read


def check(offline=False, history=False):
    DATA.mkdir(parents=True, exist_ok=True)
    with (DATA / "monitor.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run = dict(start=now(), status="running", errors={}, completed=[])
        path = DATA / "monitor.json"
        jobs = {
            "WDS": lambda: refresh.refresh(offline),
            "CBSA": lambda: tariff.refresh(offline),
            "CIMT": lambda: customs.refresh(history=history, offline=offline),
        }
        if not offline and not (DATA / "revisions/replay.json").exists():
            jobs["Vintage replay"] = revisions.replay
        for step, job in jobs.items():
            run["step"] = step
            atomic(path, run)
            try:
                job()
                run["completed"].append(step)
            except Exception as e:
                traceback.print_exc()
                run["errors"][step] = str(e) + " " + str(getattr(e, "stderr", "") or "")
        run.update(status="failed" if run["errors"] else "success", end=now())
        atomic(path, run)
        with (DATA / "checks.jsonl").open("a") as f:
            f.write(json.dumps(run) + "\n")
        return run


def watch():
    interval = max(1, int(os.environ.get("CHECK_HOURS", 24)))
    while True:
        state = read(DATA / "monitor.json", {})
        last = datetime.fromisoformat(state.get("end", "1970-01-01T00:00:00+00:00"))
        due = last + timedelta(
            hours=interval if state.get("status") == "success" else 1
        )
        atomic(
            DATA / "heartbeat.json",
            dict(at=now(), due=due.isoformat(), interval=interval),
        )
        if datetime.now(timezone.utc) >= due:
            try:
                check()
            except BlockingIOError:
                pass
        time.sleep(60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--history", action="store_true")
    args = parser.parse_args()
    if args.watch:
        watch()
    elif check(args.offline, args.history)["errors"]:
        raise SystemExit(1)
