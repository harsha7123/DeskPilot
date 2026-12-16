# Releasing

A git tag is the release, and GitHub Actions does the publishing. Nothing is uploaded from a laptop.

1. Set the new version in `pyproject.toml` (for example `0.7.1`).
2. Add a `## 0.7.1` section at the top of `CHANGELOG.md`.
3. Commit and push to `main`, and wait for CI to pass.
4. Tag and push the tag:

   ```powershell
   git tag v0.7.1
   git push origin v0.7.1
   ```

The [Release workflow](.github/workflows/release.yml) then:

- runs the full offline test suite on Windows;
- refuses to publish if the tag doesn't match the version in `pyproject.toml`, or if `CHANGELOG.md` has no section for it;
- builds `DeskPilot-v0.7.1.zip` from the tagged commit;
- creates the GitHub release with that ZIP and the changelog section as its notes.

If a step fails, nothing is published: fix it, delete the tag (`git push origin :v0.7.1` and `git tag -d v0.7.1`), and tag again.
