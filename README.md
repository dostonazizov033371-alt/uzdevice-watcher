# uzdevice-watcher

Every 5 minutes GitHub Actions checks the official CS2 news feed in Steam and public CS2 news channels for posts about big matches of top teams.
When something new appears, it commits `wake.json`, which wakes the autopilot of the Telegram channel @uzdevicee.

No secrets are stored here.
