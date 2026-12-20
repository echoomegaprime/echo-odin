// Derived label only. Keep NOAA's published max_class whenever available.
export function derivedClass(flux) {
  if (!Number.isFinite(flux) || flux <= 0) return null
  for (const [band,scale] of [['X',1e-4],['M',1e-5],['C',1e-6],['B',1e-7],['A',1e-8]]) {
    if (flux >= scale || band === 'A') {
      const tenths = Math.floor((flux / scale) * 10 + 1e-12)
      return band + (tenths / 10).toFixed(1)
    }
  }
}
