import { describe, expect, it } from "vitest";
import { formatClock, formatTime, labelize } from "./components/ui";

describe("UI helpers", () => {
  it("labelizes snake_case values cleanly", () => {
    expect(labelize("CUSTOMER_NOT_REACHABLE")).toBe("CUSTOMER NOT REACHABLE");
    expect(labelize("address_update")).toBe("Address Update");
    expect(labelize(null)).toBe("—");
  });

  it("formats ISO timestamps without crashing", () => {
    expect(formatTime("2026-12-23T10:00:00Z")).not.toBe("—");
    expect(formatClock("2026-12-23T10:00:00Z").length).toBeGreaterThan(0);
    expect(formatTime(null)).toBe("—");
  });
});
