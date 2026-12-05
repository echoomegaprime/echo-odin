GOES_SATELLITE_FEEDS = ("primary", "secondary")  # both GOES X-ray satellites SWPC serves

# Solar wind: every spacecraft in the RTSW feed is read, every minute, not only the
# newest row (Bob, 2026-12-05 17:33 CT: "use any feed that catches every flare or any
# flare that takes multiple feeds and then use them"). A reading of 10+ counts when its
# spacecraft holds 10+ for DENSITY_HOLD_MINUTES straight minutes, or another spacecraft
# also reads 10+ within DENSITY_CROSS_MINUTES; any other 10+ reading is a one-spacecraft
# blip and is set aside (listed in the provenance). Set ODIN_DENSITY_MERGE=union to count
# every reading from every spacecraft instead.
DENSITY_MERGE_RULE = os.environ.get("ODIN_DENSITY_MERGE", "confirmed").strip().lower()
DENSITY_EVENT_THRESHOLD = 10.0
DENSITY_HOLD_MINUTES = 5
DENSITY_CROSS_MINUTES = 10
DENSITY_WINDOW_MINUTES = 10  # look-back on each read: covers the time between 5-minute ticks
