const todayInVietnam = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Ho_Chi_Minh",
  year: "numeric",
  month: "numeric",
  day: "numeric",
});

const dateLabel = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "UTC",
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
});

const weekdayLabel = new Intl.DateTimeFormat("vi-VN", { timeZone: "UTC", weekday: "long" });

export const weekdayShort = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"];

export function vietnamToday() {
  const parts = Object.fromEntries(todayInVietnam.formatToParts().map(({type, value}) => [type, value]));
  return new Date(Date.UTC(Number(parts.year), Number(parts.month) - 1, Number(parts.day)));
}

export function dateKey(date: Date) {
  return date.toISOString().slice(0, 10);
}

export function parseDateKey(value: string | null) {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return undefined;
  const date = new Date(`${value}T00:00:00Z`);
  return Number.isFinite(date.getTime()) && dateKey(date) === value ? date : undefined;
}

export function shiftDays(date: Date, days: number) {
  const shifted = new Date(date);
  shifted.setUTCDate(shifted.getUTCDate() + days);
  return shifted;
}

export function weekStart(date: Date) {
  return shiftDays(date, -((date.getUTCDay() + 6) % 7));
}

export function fullDate(date: Date) {
  return dateLabel.format(date);
}

export function weekday(date: Date) {
  const label = weekdayLabel.format(date);
  return label.charAt(0).toLocaleUpperCase("vi") + label.slice(1);
}
