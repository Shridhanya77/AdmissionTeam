import { afterEach, describe, expect, it, vi } from "vitest";
import { getPublicRedirect } from "@/lib/cms";

describe("getPublicRedirect", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("preserves whether the configured redirect is permanent", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(
      JSON.stringify({ target: "/new-listing/", permanent: true }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    )));

    await expect(getPublicRedirect("/old-listing")).resolves.toEqual({
      target: "/new-listing/",
      permanent: true,
    });
  });
});
