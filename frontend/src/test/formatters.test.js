import { isMet } from "../utils/formatters";

describe("isMet", () => {
  test("75/80 proficiency below target is not Met", () => {
    expect(isMet(0.75, 0.8)).toBe(false);
  });

  test("80/80 proficiency equal to target is Met", () => {
    expect(isMet(0.8, 0.8)).toBe(true);
  });

  test("90/80 proficiency above target is Met", () => {
    expect(isMet(0.9, 0.8)).toBe(true);
  });
});