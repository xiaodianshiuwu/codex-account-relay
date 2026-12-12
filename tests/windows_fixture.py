"""Synthetic data for an isolated CI window only."""
import os
import time
from compression import zstd
from pathlib import Path

from codex_relay.authfile import write_auth
from codex_relay.store import Store, RelayPaths
from tests.helpers import make_auth, write_rollout, write_state_db


def seed():
    if os.environ.get("CODEX_RELAY_TEST_MODE") != "1":
        raise RuntimeError("Requires test mode")
    paths = RelayPaths(Path(os.environ["CODEX_RELAY_HOME"]), Path(os.environ["CODEX_HOME"]))
    for root in (paths.relay_home, paths.codex_home):
        root.mkdir(parents=True, exist_ok=False)
    store = Store(paths)
    for i, alias in enumerate(["Studio", "Personal"]):
        auth = make_auth(f"acct-{i}", f"{alias.lower()}@example.com")
        profile = store.add_profile(alias, auth)
        profile["display_name"] = alias
        profile["usage"] = {key: {"used_percent": percent, "resets_at": int(time.time()) + 36000}
                            for key, percent in [("primary", 100 if i else 28), ("secondary", 57-i*20)]}
        if not i:
            write_auth(paths.auth_path, auth)
    store.save_state()
    rollout = paths.codex_home / "example.jsonl"
    write_rollout(rollout)
    rollout.with_suffix(".jsonl.zst").write_bytes(zstd.compress(rollout.read_bytes()))
    rollout.unlink()
    write_state_db(paths, [dict(id=f"11111111-1111-4111-8111-11111111111{i}", rollout_path=str(rollout),
                                creator_account_id="acct-0", title=title, cwd="C:/Workspace/Studio",
                                updated_at=int(time.time())-3600*i)
                           for i, title in enumerate(["Design system", "Desktop integration", "Review tests", "Cache metrics"])])


if __name__ == "__main__":
    seed()
