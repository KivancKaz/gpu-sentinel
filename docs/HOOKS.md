# Optional watch notifications

Outbound delivery requires both the --hooks switch and destination settings. The dashboard, tray and CLI status checks do not need these credentials. Only configure a destination you own or have permission to notify. Starting a configured watcher can immediately send a pause signal and later resume requests. Test with a separate queue first.

Supply settings to the watch process through its environment. Use a secret manager and keep tokens and webhook URLs out of source code, screenshots, shell history and JSON files. Remove the variables and restart the watcher to disable delivery.

| Destination | Environment settings |
|---|---|
| Telegram | GPU_SENTINEL_TELEGRAM_TOKEN and GPU_SENTINEL_TELEGRAM_CHAT_ID |
| Discord | GPU_SENTINEL_DISCORD_WEBHOOK containing the HTTPS URL copied from Discord |
| Queue | GPU_SENTINEL_WEBHOOK containing a dedicated HTTPS endpoint, plus optional GPU_SENTINEL_WEBHOOK_TOKEN for bearer authentication |

Start the watcher after configuring only the intended destinations.

    python -m gpu_sentinel watch --hooks --config settings.example.json --signal queue.sentinel.json

Telegram and Discord receive short messages when GPU state, permission or a temperature warning changes. A ready GPU may still have a pause action during the idle grace period. Notifications omit process names, usernames, local paths and sensor history. The Discord adapter disables mentions.

## Queue receiver contract

The queue endpoint receives a JSON POST on transitions and approximately every four seconds while permission remains active. The following example uses illustrative Unix timestamps.

    {
      "gpu": 0,
      "state": "ready",
      "action": "resume",
      "thermal": false,
      "timestamp": 1800000000.0,
      "expires_at": 1800000008.0
    }

Require authentication, synchronize clocks and reject stale or out-of-order updates. Accept resume only for the intended GPU, ready state and an unexpired eight-second lease. Default to pause at startup, at expiry, on malformed records and after any explicit pause. Pause records have a null expiry. Use one watcher per queue. Return HTTP 2xx promptly. The receiver must enforce the lease locally even when the watcher crashes or connectivity fails.

The sender coalesces pending changes to the most recent state. Each destination has a separate background worker, a three-second socket timeout and no redirect handling. Graceful shutdown waits up to 3.5 seconds in total. Delivery is best effort. Errors print the destination type only. No retries for chat transitions are guaranteed. A delayed request can arrive after a newer decision. Keep the local signal check for local jobs. The adapter cannot itself suspend a process, Docker container or third-party queue.

## Provider references

- [Telegram Bot API](https://core.telegram.org/bots/api#sendmessage)
- [Discord webhook API](https://docs.discord.com/developers/resources/webhook#execute-webhook)

Run offline unit tests with `python -m unittest test_hooks`. Tests mock all outbound requests.
