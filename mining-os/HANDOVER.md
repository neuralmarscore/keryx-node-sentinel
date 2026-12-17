# Handover: Keryx Mining OS (stage 1 + stage 2 work in progress)

This folder is meant to move into its own repository `neuralmarscore/keryx-mining-os`.

**Keep `mining-os/miner-profile.json` on `main` of keryx-node-sentinel.** Stage 1 installs that are already out fetch it from
`https://raw.githubusercontent.com/neuralmarscore/keryx-node-sentinel/main/mining-os/miner-profile.json`
(`PROFILE_URL` in `bin/keryxos.py`). When the new repo takes over, change the URL there, and keep the old file in
sync for a while.

## Stage 1 (released on main, being tested)
`install.sh` / `uninstall.sh`, `bin/keryx-update`, `bin/keryx-setup`, `bin/keryx-miner-run`, `bin/keryxos.py`, `systemd/*`.
17 local tests passed (fake GitHub, fake miner, no GPU/systemd).

## Stage 2 (work in progress, new in this branch)

| File | What it does |
|---|---|
| `bin/keryx-web` | Setup wizard in the browser on port 80, in the Sentinel look. It is protected by a 6-digit setup code, shown on the rig screen and in the QR code. Steps: wallet → node → GPUs & storage → install with live log. Once set up, it forwards to Sentinel on :8501. **Tested locally end to end with Playwright.** |
| `bin/keryx-console` | Status screen on tty1, with the ASCII logo, network, GPUs and the setup QR code (live status after setup). Login stays on Ctrl+Alt+F2. |
| `bin/keryx-firstboot` | Runs once on first start: grows the root partition to the full stick, creates the identity (machine id, host name, SSH keys), and installs the NVIDIA driver via `ubuntu-drivers`, then reboots. |
| `bin/keryx-data-disk` | Erases a spare disk and mounts it for the AI models. Only runs after the user confirms in the wizard; refuses the system disk and mounted disks. |
| `bin/keryxos.py` | Gained `write_rig()` (shared by the wizard and `keryx-setup`) and `lan_ip()`. |
| `bin/keryx-update` | `sentinel` now also refreshes the OS tools from `mining-os/` inside the Sentinel release. **In the new repo, change this to the OS repo's own releases.** |
| `systemd/keryx-{web,console,firstboot}.service` | New units. |
| `image/build-image.sh` | Builds the image. See below. |
| `image/github-workflow-build-image.yml` | Workflow that builds the image and attaches it to a release. Moved out of `.github/workflows` so it does not run here. In the new repo, put it in `.github/workflows/`. |

### `image/build-image.sh`
- Builds a debootstrap Ubuntu 24.04 minbase raw image, 6 GB, GPT with BIOS-boot, EFI and root partitions.
- UEFI boot uses the signed shim and grub, written with mtools. BIOS boot uses `grub-install`, but only where loop partition devices exist (they do on GitHub runners).
- Sentinel is baked in from the checkout.
- The miner and the NVIDIA driver are **not** in the image; both are downloaded on the rig.
- Maintenance user is `miner` with password `keryx`, and the password must be changed at first login.
- SSH is off by default.

### Status and open points
- One local build ran through. It was UEFI-only here, because this container has no partition devices.
- **The compressed image is 2.18 GB, over GitHub's 2 GiB release-asset limit.** Slim it down:
  - Replace the full `linux-firmware` with only network and GPU firmware, or fetch firmware at first start.
  - Drop the microcode packages, or move them to first start.
  - Zero free space before packing, and try `xz -9e`.
- **Not tested yet:**
  - booting the image (QEMU/OVMF or real hardware)
  - first-boot driver install
  - `keryx-data-disk` on a real disk
  - BIOS boot path
  - systemd units on a real system
- Secure Boot: the driver from `ubuntu-drivers` uses Canonical-signed prebuilt modules where available. If DKMS is needed, Secure Boot has to be off. Mention this in the README.
- The OS self-update should come from the new repo's releases, not Sentinel's (see `keryx-update`).
