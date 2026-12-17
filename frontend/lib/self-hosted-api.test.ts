import { describe, expect, it, beforeEach, afterEach } from "vitest";
import {
  isSelfHostedDeployment,
  resolveServerApiBase,
} from "./self-hosted-api";

describe("self-hosted API resolution", () => {
  const env = process.env;

  beforeEach(() => {
    process.env = { ...env };
    delete process.env.API_BASE_URL;
    delete process.env.INTERNAL_API_BASE;
    delete process.env.SELF_HOSTED;
    delete process.env.VERCEL;
    delete process.env.NEXT_PUBLIC_API_BASE;
    delete process.env.NEXT_PUBLIC_SITE_URL;
  });

  afterEach(() => {
    process.env = env;
  });

  it("uses loopback for nip.io site URL", () => {
    process.env.NEXT_PUBLIC_SITE_URL = "http://admissionteam.191-215-52-117.nip.io";
    expect(isSelfHostedDeployment()).toBe(true);
    expect(resolveServerApiBase()).toBe("http://127.0.0.1:8000/api");
  });

  it("prefers explicit API_BASE_URL", () => {
    process.env.NEXT_PUBLIC_SITE_URL = "http://admissionteam.191-215-52-117.nip.io";
    process.env.API_BASE_URL = "http://10.0.0.2:8000/api";
    expect(resolveServerApiBase()).toBe("http://10.0.0.2:8000/api");
  });

  it("falls back to Render on Vercel without self-host signals", () => {
    process.env.VERCEL = "1";
    process.env.NEXT_PUBLIC_SITE_URL = "https://admission-team.vercel.app";
    expect(isSelfHostedDeployment()).toBe(false);
    expect(resolveServerApiBase()).toBe("https://admissionteam-backend.onrender.com/api");
  });
});