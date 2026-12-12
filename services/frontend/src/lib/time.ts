const ZONE = "Asia/Jerusalem";

/** Offset of ZONE from UTC, in ms, at the instant `utcMs`. */
function offsetAt(utcMs: number): number {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone: ZONE, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit", second: "2-digit",
    }).formatToParts(new Date(utcMs)).map((p) => [p.type, p.value]),
  );
  const asUtc = Date.UTC(+parts.year, +parts.month - 1, +parts.day, +parts.hour, +parts.minute, +parts.second);
  return asUtc - utcMs;
}

/** The wall-clock date ("YYYY-MM-DD") and time ("HH:MM") in Israel at `at`, whatever the device's time zone:
 *  the default "when" of a new record (the server reads the form's date and time as Israel time). */
export function jerusalemNow(at: Date = new Date()): { date: string; time: string } {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat("en-US", {
      timeZone: ZONE, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
    }).formatToParts(at).map((x) => [x.type, x.value]),
  );
  return { date: `${p.year}-${p.month}-${p.day}`, time: `${p.hour}:${p.minute}` };
}

const DAY = 86_400_000;

/** How old something is, in words ("לפני 4 חודשים"), only once it is more than 7 whole days old; otherwise null.
 *  Days up to two weeks, then weeks, months (of 30 days) and years (of 365 days). */
export function ageText(iso: string, now: number = Date.now()): string | null {
  const then = Date.parse(iso);
  if (Number.isNaN(then)) return null;
  const days = Math.floor((now - then) / DAY);
  if (days <= 7) return null;
  const say = (n: number, one: string, two: string, many: string) => `לפני ${n === 1 ? one : n === 2 ? two : `${n} ${many}`}`;
  if (days < 14) return `לפני ${days} ימים`;
  if (days < 30) return say(Math.floor(days / 7), "שבוע", "שבועיים", "שבועות");
  if (days < 365) return say(Math.floor(days / 30), "חודש", "חודשיים", "חודשים");
  return say(Math.floor(days / 365), "שנה", "שנתיים", "שנים");
}

/**
 * A date ("YYYY-MM-DD") and time ("HH:MM") typed by a user in Israel, as a UTC ISO string.
 * Independent of the server's own time zone. Returns null for invalid input.
 */
export function jerusalemToIso(date: string, time: string): string | null {
  const d = /^(\d{4})-(\d{2})-(\d{2})$/.exec(date);
  const t = /^(\d{2}):(\d{2})$/.exec(time);
  if (!d || !t) return null;
  const [y, mo, da, h, mi] = [+d[1], +d[2], +d[3], +t[1], +t[2]];
  const wall = Date.UTC(y, mo - 1, da, h, mi);
  const check = new Date(wall);
  if (check.getUTCMonth() !== mo - 1 || check.getUTCDate() !== da || h > 23 || mi > 59) return null;
  // Two passes settle the offset around DST changes.
  let utc = wall - offsetAt(wall);
  utc = wall - offsetAt(utc);
  return new Date(utc).toISOString();
}
