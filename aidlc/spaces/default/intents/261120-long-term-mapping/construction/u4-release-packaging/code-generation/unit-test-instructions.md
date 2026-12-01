# Release Packaging Unit Test Instructions

## Setup

Use the existing Python 3 standard-library unittest discovery and temporary directory fixtures. Confirm the runner before the first Red step with the exact U4 discovery command. An initial zero count is expected before U4 test files exist. The three named U4 files must be discovered once written.

## Commands

```bash
python3 -m unittest discover -s tests -p 'test_release_*.py' -v
```

Use `python3 -m unittest discover -s tests -p 'test_release_evidence.py' -v`, `python3 -m unittest discover -s tests -p 'test_release_archive.py' -v`, or `python3 -m unittest discover -s tests -p 'test_release_cli.py' -v` for its Red/Green/Refactor cycle. Record the failing test assertion, then the successful repeat after implementation. Use the install directory and shell entry-point smoke check for the release integration path.

## Expected coverage targets

Cover five to eight cases per component. Include successful archive production, release denial on invalid evidence, previous-artifact preservation, clean extraction, and dependency-free verification after the ROS environment is installed. Build and Test applies the existing 90% application Python floor with branch measurement and the current ROS coverage denominator. Keep that floor and denominator for assembled verification.

## Fixtures and evidence

Use tiny private temporary directories with explicitly simulated firmware and ROS files, versioned provider records, known digests, and a controlled test command. Cover a same-run wrong-revision result, an incompatible interface, conflicting or absent software evidence, archive tampering, escaping entries, and an interrupted candidate. Fixture evidence exercises controls without claiming a real release or commissioning a robot. Target-laptop results, real CI results, and hardware observations use their actual environment and revision.
