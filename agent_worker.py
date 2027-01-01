#!/usr/bin/env python3
"""Standalone Agent Team worker server (background process).

Run this in its own window to keep working tasks even when the EarnStudio
browser page is closed:

    python agent_worker.py

It processes the same queue the EarnStudio Agent Team page shows. Ctrl+C stops.
Agents only prepare drafts/deliverables on this PC - publishing and payments
always stay with the owner.
"""
import time

import agent_workers as aw


def main():
    aw.init_db()
    aw._set_setting("worker_on", "1")
    print("EarnStudio Agent Team worker running (queue: %s)" % aw.DB_PATH)
    print("Close this window or press Ctrl+C to stop.")
    try:
        while True:
            done = aw.process_queue(limit=5)
            for t in done:
                print("[%s] task #%s (%s) -> %s" % (aw._now(), t["id"], t["title"][:50], t["status"]))
            time.sleep(5)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
