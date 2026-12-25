# beads (`bd`)

The issue graph my agent harness (`wer`) keeps its jobs, decisions and approvals in; `wer` does not run without it.
Home Manager installs the official release in `release.json`; the dev container Feature `personal` installs the same
version where the docker host has no Nix (through `nix/home/devcontainer.nix`).

To update: change `version` in `release.json`, and each hash to the asset's sha256 from the release page:

```sh
nix hash convert --hash-algo sha256 --to sri <sha256>
```

A new `bd` may change the format of a store it opens, and an older one may not read it after that. So export the store
first (`bd export --all`), run the harness's tests on the new version (`pytest --real`), and update every machine that opens
the same store together. A copy in a project's `~/.local/bin` comes first in `PATH`: remove it after the switch.
