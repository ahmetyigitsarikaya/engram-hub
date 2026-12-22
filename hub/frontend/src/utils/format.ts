export function formatSizeKb(kb: number | null | undefined, locale: string): string {
  if (typeof kb !== "number" || !Number.isFinite(kb) || kb <= 0) return "0 KB";
  if (kb >= 1024) {
    return `${new Intl.NumberFormat(locale, {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    }).format(kb / 1024)} MB`;
  }
  return `${new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(Math.round(kb))} KB`;
}
