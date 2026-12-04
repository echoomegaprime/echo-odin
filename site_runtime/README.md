# OdinThor public site

Run the Python 3.10+ service from an immutable checkout. It binds IPv4 loopback. The existing ingress supplies public HTTPS. It serves the globe at `/globe/`, installers at `/plugins/`, verified package bytes at `/downloads/`, and Streamable HTTP at `/mcp`.

```sh
python3 -B site_runtime/serve.py --port 18777 --snapshot /home/forge/odinthor/site/snapshot.json --quake-cache /home/forge/odinthor/data/earthquakes.geojson
```

The existing independent snapshot timer owns the Odin file. The service refreshes the USGS magnitude 2.5+ past-day GeoJSON every five minutes, writes complete snapshots atomically, and retains the source generation time after an upstream failure. Store both files outside the checkout. Use the identical command on a separate loopback port for preview, with a separate quake cache.

Run `python -B scripts/certforge_journey.py` before staging. Activate a certified immutable checkout using the site-specific service’s ExecStart override. Preserve the previous unit definition and release path. To roll back, restore that override, reload the user service manager, restart only the site unit, and check the origin with the public Host header. Keep the public snapshot timer running. Do not restore a homepage containing an operator bridge credential.

Jason — Coding Innovator and Designer · Echo — Builder and Finisher.
