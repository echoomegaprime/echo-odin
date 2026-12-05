# Merged feeds — install helper

`apply_patch.py` splices the merged-feed code (`block_a.py`, `block_b.py`,
`block_c.py`) into an installed `odin_feeds.py` that differs from this
repository's copy, such as the live one on QUENCH. It writes the patched file
to the path you give and changes nothing else.

```text
python apply_patch.py <installed odin_feeds.py> <patched output .py>
```

It exits without writing if any anchor is missing or appears more than once,
and it compiles the result. The blocks are the same code that is in this
repository's `odin_feeds.py`; `test_odin_feeds_merge.py` tests it. What the
merge does and the `ODIN_DENSITY_MERGE` setting are described in
`docs/OPERATIONS.md` ("Every feed, merged").
