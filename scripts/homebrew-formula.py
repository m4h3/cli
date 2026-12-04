#!/usr/bin/env python3
"""Generate a Homebrew formula from a published CLI release's SHA256SUMS."""

import argparse
from pathlib import Path
import re


MACOS_TARGETS = {
    "arm": "aarch64-apple-darwin",
    "intel": "x86_64-apple-darwin",
}


def read_checksums(manifest: Path, archives: set[str]) -> dict[str, str]:
    checksums = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        fields = line.split(maxsplit=1)
        if len(fields) != 2:
            continue
        checksum, name = fields
        name = name.removeprefix("*")
        if name not in archives:
            continue
        if name in checksums:
            raise ValueError(f"duplicate checksum for {name}")
        if re.fullmatch(r"[0-9a-fA-F]{64}", checksum) is None:
            raise ValueError(f"invalid SHA-256 for {name}")
        checksums[name] = checksum.lower()
    missing = archives - checksums.keys()
    if missing:
        raise ValueError(f"missing checksums for {', '.join(sorted(missing))}")
    return checksums


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="published release version in X.Y.Z format")
    parser.add_argument("manifest", type=Path, help="the release's SHA256SUMS file")
    args = parser.parse_args()
    if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", args.version) is None:
        parser.error("version must be in X.Y.Z format")

    archives = {
        cpu: f"proofline-{target}.tar.gz" for cpu, target in MACOS_TARGETS.items()
    }
    try:
        checksums = read_checksums(args.manifest, set(archives.values()))
    except (OSError, ValueError) as error:
        parser.error(str(error))

    release_url = f"https://proofline.sh/cli/download/{args.version}"
    architecture_blocks = "\n\n".join(
        f'  on_{cpu} do\n'
        f'    url "{release_url}/{archive}"\n'
        f'    sha256 "{checksums[archive]}"\n'
        '  end'
        for cpu, archive in archives.items()
    )
    print(f'''class Proofline < Formula
  desc "Command-line client for the Proofline review API"
  homepage "https://proofline.sh/"
  version "{args.version}"
  license "Apache-2.0"

  depends_on :macos

{architecture_blocks}

  def install
    bin.install "proofline"
    generate_completions_from_executable(bin/"proofline", "completions")
  end

  test do
    assert_match version.to_s, shell_output("#{{bin}}/proofline --version")
    assert_operator (bash_completion/"proofline").size, :>, 0
    assert_operator (zsh_completion/"_proofline").size, :>, 0
    assert_operator (fish_completion/"proofline.fish").size, :>, 0
  end
end''')


if __name__ == "__main__":
    main()
