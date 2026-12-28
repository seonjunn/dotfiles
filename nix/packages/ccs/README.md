# CCS

`nix/home/agents.nix` installs this package in the common Home Manager profile.
`package.json` pins the CCS release; `package-lock.json` pins its npm dependencies.
The published bundle already contains the CLI and dashboard. Npm lifecycle scripts
are disabled because CCS install/uninstall hooks can change account data in `~/.ccs`.

To update, change the CCS version in `package.json`, regenerate the lock with
`npm install --package-lock-only --ignore-scripts --no-audit --no-fund` here, and
update `npmDepsHash` in `default.nix`. Build on Linux and macOS before rollout;
check CLI startup and bcrypt loading (the dashboard uses its native module).

`plugin-directory-files-stay-local.patch` is upstream pull request 1870 on the built file.
Without it every start may back up the 7 MB plugin list twice, under a lock all accounts share.
It covers the Nix package only, not the npm install of `setup.sh`. The build fails when it no
longer applies: drop it once the pinned release has the change.

`ccs update` (and `ccs --update`) never runs CCS's own npm updater from this package:
the store path is read-only. If a `ccs-nix-update` command is on `PATH`, the wrapper
hands the call to it (a machine that rolls out updates can do the steps above there);
otherwise it prints where updates come from and exits 1.

The standalone bootstrap reads the same release from `package.json`. On Home
Manager machines, apply the Home Manager configuration instead of installing a
second global npm copy. Accounts, credentials, profiles and conversations are
owned by CCS and are not part of this package.
