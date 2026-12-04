import { rm } from "node:fs/promises";
import { resolve } from "node:path";

// Vercel starts with a clean workspace; deleting .next there is unnecessary
// and has failed Windows/OneDrive local builds with EINVAL readlink.
if (process.env.VERCEL) {
  process.exit(0);
}

try {
  await rm(resolve(process.cwd(), ".next"), { force: true, recursive: true });
} catch (error) {
  const locked = error && typeof error === "object" && "code" in error && ["EPERM", "EBUSY", "EINVAL"].includes(error.code);
  // Dev can recover an existing cache; production builds must start from a clean one.
  if (!locked || process.env.npm_lifecycle_event !== "predev") {
    if (locked) {
      console.warn("Next cache could not be removed; continuing with the existing cache.");
      process.exit(0);
    }
    throw error;
  }
  console.warn("Next cache is locked by Windows/OneDrive; continuing with the existing dev cache.");
}
