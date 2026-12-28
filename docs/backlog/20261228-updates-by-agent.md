# Let an AI agent update the tunnel and libraries

ID: 20261228-updates-by-agent · Status: szkic

The version of `cloudflared` in `deploy/tunnel/compose.yaml` and the libraries of the app change only by hand. Updating them needs judgement and tests, so an AI agent could do it on a schedule. **To verify before turning it on.**

Proposed run, once a month:

1. Read the release notes and update the versions on a branch.
2. Run all tests and checks of the repository.
3. Deploy, then run `deploy/check.py` and compare the times with [the measured ones](../decisions/20261223-public-hosting.md#measured-on-the-device).
4. Return to the previous image when anything fails, and report what was done.

To verify:

- Whether the agent may merge and deploy by itself, or only prepares changes for approval.
- Whether a schedule on the laptop is enough. It works only while the laptop is on, and an agent in the cloud cannot reach the device.
- How to update without `sudo`. Docker does not need it; [the system](20261228-system-updates.md) is updated separately.
- That updated libraries do not change the results of the models.
