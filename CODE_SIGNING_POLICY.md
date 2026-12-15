# Code signing policy

> **Status:** the Windows program is **not signed yet**. This policy describes how signing will work once the project is accepted for free open-source code signing. Until then, Windows SmartScreen shows a warning on first start.

Once signing is active:

> Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).

## What gets signed

Only the program built from this repository: `KeryxNodeSentinel.exe` in the Windows release ZIP. It is built automatically by GitHub Actions from the public source code (see `.github/workflows/build.yml`) for every published release. No third-party programs are signed.

## Team roles

| Role | Who |
| --- | --- |
| Author (committer) | [RaRan88 (neuralmarscore)](https://github.com/neuralmarscore) |
| Reviewer | [RaRan88 (neuralmarscore)](https://github.com/neuralmarscore) |
| Approver (approves each signing request) | [RaRan88 (neuralmarscore)](https://github.com/neuralmarscore) |

Changes from outside contributors are reviewed by the reviewer before they are merged. Every signing request is approved by hand.

## Privacy

See [PRIVACY.md](PRIVACY.md). The program does not transfer data to any system that you did not choose, except the lookups listed there, and each of them can be switched off.
