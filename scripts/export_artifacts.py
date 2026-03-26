import argparse
import shutil
from pathlib import Path

from .common import ARTIFACTS_DIR, ROOT_DIR, utc_timestamp


def main() -> int:
    parser = argparse.ArgumentParser(description="Export artifacts as a zip bundle.")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument(
        "--scope",
        choices=["all", "diagnostics", "test-runs", "captures"],
        default="all",
    )
    args = parser.parse_args()

    scope_root = {
        "all": ARTIFACTS_DIR,
        "diagnostics": ARTIFACTS_DIR / "diagnostics",
        "test-runs": ARTIFACTS_DIR / "test-runs",
        "captures": ARTIFACTS_DIR / "captures",
    }[args.scope]
    bundle_name = args.output or (ROOT_DIR / f"network-validation-lab-{args.scope}-{utc_timestamp()}")
    bundle_path = shutil.make_archive(str(bundle_name), "zip", root_dir=scope_root)
    print(f"Artifact bundle exported: {bundle_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
