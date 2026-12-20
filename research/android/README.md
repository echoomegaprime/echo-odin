# ODINTHOR Solar · private Android sender

This is a separate phone-side sender. Leave the FORGE SMS provider disabled to avoid duplicates. Web Push is independent. The phone reads the public solar-events.json over HTTPS and composes local templates. There is no remote SMS interface, no ADB dependency after installation and no incoming SMS access.

Build on QUENCH with JDK 17, Android platform 36 and build tools 35.0.0. Keep private/ restricted to the owner. Supply private/recipients.json as an array of the two authorized US E.164 phone numbers in Bobby, Jason order. Run build.ps1 with PowerShell. Retain the original private signing store for upgrades. The APK contains the numbers and must remain private. Never commit or distribute private/ or any APK.

Preview uses real observations without sending. The operator enables texts and grants Android permissions on the device. Select a default SMS SIM. Only events issued after activation qualify. Monitor checks about every two minutes while running. A persisted Android job requests periodic background checks at 15-minute intervals. Android may defer jobs or stop apps. Reopen after a force stop. Stop automatic texts cancels both mechanisms. Carrier charges can apply.

Timestamps and source health gate sending. Expiration windows are 60 minutes for flares, 30 for geomagnetic bulletins and 120 for ETA notices capped at predicted arrival. Retries apply to definite radio-off and no-service results only, up to four attempts including the original. Ambiguous attempts remain recorded to avoid duplicates. A carrier report alone is not proof a person received an alert. Do not rely on this for emergency warning.
