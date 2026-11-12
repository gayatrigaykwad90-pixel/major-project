import { beforeEach, describe, expect, it, vi } from "vitest";

const request = vi.hoisted(() => vi.fn());
vi.mock("../services/api", () => ({ request }));

import { getCareers } from "../services/careerApi";

describe("career catalogue API", () => {
  beforeEach(() => {
    request.mockReset();
  });

  it("loads every page so careers beyond the first 100 can be selected", async () => {
    const firstPage = Array.from({ length: 100 }, (_, index) => ({ id: index + 1, name: `Career ${index + 1}` }));
    const lastPage = [{ id: 101, name: "Career 101" }];
    request.mockResolvedValueOnce(firstPage).mockResolvedValueOnce(lastPage);

    await expect(getCareers()).resolves.toEqual([...firstPage, ...lastPage]);
    expect(request).toHaveBeenNthCalledWith(1, "/careers?limit=100&offset=0");
    expect(request).toHaveBeenNthCalledWith(2, "/careers?limit=100&offset=100");
  });
});
