const SHORT_MONTHS = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
];

/**
 * Formats an ISO date string (YYYY-MM-DD or ISO timestamp) into "07 Dec 2026".
 */
export function formatShortDate(value) {
  if (!value) return '—';
  const raw = String(value).trim();
  const datePart = raw.slice(0, 10);
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(datePart);
  if (match) {
    const year = match[1];
    const monthIndex = Number(match[2]) - 1;
    const day = match[3];
    const monthName = SHORT_MONTHS[monthIndex];
    if (monthName) {
      return `${day} ${monthName} ${year}`;
    }
  }
  const parsed = new Date(raw);
  if (Number.isNaN(parsed.getTime())) return raw;
  const dd = String(parsed.getDate()).padStart(2, '0');
  const mmm = SHORT_MONTHS[parsed.getMonth()];
  const yyyy = parsed.getFullYear();
  return `${dd} ${mmm} ${yyyy}`;
}

/**
 * Formats an ISO timestamp into "07 Dec 2026, 14:32:08".
 */
export function formatShortDateTime(value) {
  if (!value) return '—';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return String(value);
  const dd = String(parsed.getDate()).padStart(2, '0');
  const mmm = SHORT_MONTHS[parsed.getMonth()];
  const yyyy = parsed.getFullYear();
  const hh = String(parsed.getHours()).padStart(2, '0');
  const mm = String(parsed.getMinutes()).padStart(2, '0');
  const ss = String(parsed.getSeconds()).padStart(2, '0');
  return `${dd} ${mmm} ${yyyy}, ${hh}:${mm}:${ss}`;
}

/**
 * Formats a numeric percentage to one decimal place (e.g., "71.4%").
 */
export function formatPercent(value) {
  const num = Number(value);
  if (!Number.isFinite(num)) return '0.0%';
  return `${num.toFixed(1)}%`;
}

/**
 * AttendDB attendance thresholds:
 * - >= 80%: healthy emerald ("success")
 * - 75% to <80%: borderline ochre-amber ("warning")
 * - < 75%: critical defaulter crimson ("danger")
 */
export function getAttendanceVariant(percentage) {
  const num = Number(percentage);
  if (!Number.isFinite(num)) return 'neutral';
  if (num >= 80) return 'success';
  if (num >= 75) return 'warning';
  return 'danger';
}

/**
 * Returns AttendDB standing label and semantic variant:
 * - >= 80%: Regular (success)
 * - 75% to <80%: Borderline (warning)
 * - < 75%: Defaulter <75% (danger)
 */
export function getStandingInfo(percentage) {
  const variant = getAttendanceVariant(percentage);
  if (variant === 'success') return { label: 'Regular', variant };
  if (variant === 'warning') return { label: 'Borderline', variant };
  if (variant === 'danger') return { label: 'Defaulter <75%', variant };
  return { label: 'Unknown', variant: 'neutral' };
}
