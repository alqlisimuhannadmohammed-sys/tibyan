import type { ClockPort } from "../ports/types";

export class RealClock implements ClockPort {
  now(): number {
    return Date.now();
  }
  randomUuid(): string {
    return crypto.randomUUID();
  }
}
