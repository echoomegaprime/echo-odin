# ODINTHOR delivery and check-ins

Open [My Safety Desk](https://odinthor.echo-op.com/globe/watch/#protect) in a compatible browser. Keep local emergency channels and official phone alerts enabled. Coverage, subscription checks and delivery are best effort.

## Weather notifications

1. Save a US point with consent. The foreground watch queries NWS directly.
2. Open **Background weather alerts**, select one point and review the separate storage and delivery consent. Grant browser permission when prompted.
3. Open the setup notification within ten minutes using the same browser profile. Confirm the desk reports a confirmed subscription. If it shows queued, sent, off or delayed, do not assume the device is receiving alerts.
4. Use **Stop & erase** before removing the point, changing profiles or clearing browser data. Renew after 30 days.

Only NWS Actual Severe or Extreme alerts qualify. The service checks for updates and cancellations before sending. It does not issue evacuation orders, deliver all-clear messages or use earthquake research as an alert trigger. Push can fail if a device, OS, network or browser provider blocks it. A successful provider request does not establish that a person saw an alert.

The service stores a browser subscription, a single coordinate pair, an expiring random setup challenge, enrollment state and event identifiers outside the web root. Browser credentials stay on the device. Registration uses a device capability, separate from the private group code. A stop operation removes the enrollment and its delivery history. Periodic cleanup removes expired records. The worker processes up to eight enrollments per cycle, with a ceiling of 100 records. Checks may take multiple cycles. Review throughput before increasing capacity.

## Private groups

Create a group and share its invite privately. Members join on their own devices. Each member can post one current status, including an acknowledgment. Updates are encrypted in the browser with AES-GCM. Each post replaces that device's prior entry. Up to twelve entries are retained for 24 hours. Leave to erase the local membership and that device's server entry. Participants who have the code can read or post, so treat names as self-reported. Start a new group if a code is disclosed. This does not verify identities, share GPS or contact emergency services.

## Deployment and recovery

The web process serves the POST-only device endpoint. Use the dedicated virtual environment for the sender and keep its VAPID key and database private. Never commit them. The deployment requires the same home directory for the web process and the sender. The service and timer files in units use the FORGE release path. The web process requires a restart when changing its Python modules.

Install the pinned dependencies from protect/push-requirements.txt in the private notice environment. Initialize the worker before enabling its timer. Protect the state directory with mode 0700. The key is generated once. Do not rotate it silently because existing subscriptions bind to its public key. Monitor the worker, failed provider attempts and pending queue age. The preview server is loopback only and uses the configured storage.

Run protect/audit_network.py with the HTTPS origin for the public metadata and rejection checks. The two-browser test in protect/verify_network.py creates and removes temporary check-ins. The separate protect/push_check.py uses a new isolated browser profile and sends a real setup push. It closes Watch, waits 72 seconds, verifies the notification after reopening and clears the test enrollment. It does not activate real hazard delivery.

To roll back, stop and disable odinthor-notice.timer and stop the sender. Restore the prior web process and Watch assets from 45dd267, restart the site, and verify HTTPS. Preserve private data for existing consent and deletion obligations. Do not roll back the signed forecast ledger. Offline clients may need to reopen the site online for service worker updates.
