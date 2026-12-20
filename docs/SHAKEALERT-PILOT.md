# Earthquake early warning integration status

ODINTHOR does not currently distribute ShakeAlert messages. The USGS catalog supplies observations after detection. Experimental forecast scores and NWS weather notifications must remain separate from earthquake early warning.

Use the [USGS phone setup page](https://www.usgs.gov/programs/earthquake-hazards/be-shakealertr-safe) for official alert options in California, Oregon and Washington.

## Licensing and test gates

- Consult the [ShakeAlert licensing center](https://www.shakealert.org/technical-partner-resources/shakealert-licensing-center/) for the pilot agreement and statement of work process. Maintain application drafts, agreements and restricted credentials outside the public repository.
- Keep the pilot entirely separate from public subscriptions and the minute-based NWS worker. Require explicit approval of transport, operating area, thresholds and test recipients.
- Test redundant receivers, message ordering, duplicate suppression, corrections, cancellations, geographic boundaries, outage recovery and end-to-end timing. Measure device display separately from server acceptance. Count missing receipts.
- Review performance and training evidence with USGS before any public rollout. Never substitute an earthquake catalog or model forecast for a licensed message stream.

## Weather feed resilience

When the national NWS GeoJSON request fails, the collector checks NWS Atom during that same refresh. It rejects stale or paginated responses. If both sources fail the signed feed reports unavailability. This affects the national watch list. Personal weather checks still use the NWS point endpoint.
