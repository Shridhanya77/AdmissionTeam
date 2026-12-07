import { describe, expect, it } from "vitest";
import {
  appendLocationActivity,
  emptyLocationActivity,
  normalizeLocationActivity,
  rankLocationActivity,
  recentLocationSelections,
  type ActivityLocation,
  type LocationActivityEvent,
} from "./location-activity";

const now = Date.parse("2026-12-05T00:00:00.000Z");
const countryId = "11111111-1111-4111-8111-111111111111";

function location(stateId: string, stateName: string): ActivityLocation {
  return {
    country_id: countryId,
    state_id: stateId,
    state_name: stateName,
    state_slug: stateName.toLowerCase(),
    city_id: null,
    city_name: null,
    city_slug: null,
    category: "BOARDING_SCHOOL",
  };
}

function event(
  kind: LocationActivityEvent["kind"],
  stateId: string,
  stateName: string,
  occurredAt: string,
  extras: Partial<LocationActivityEvent> = {},
): LocationActivityEvent {
  return {
    kind,
    location: location(stateId, stateName),
    occurred_at: occurredAt,
    ...extras,
  };
}

describe("location activity", () => {
  it("ranks the state with greater recent active browsing time higher", () => {
    let activity = emptyLocationActivity();
    activity = appendLocationActivity(
      activity,
      event("state_selection", "22222222-2222-4222-8222-222222222222", "Karnataka", "2026-12-04T00:00:00.000Z"),
      now,
    );
    activity = appendLocationActivity(
      activity,
      event("active_time", "22222222-2222-4222-8222-222222222222", "Karnataka", "2026-12-04T00:10:00.000Z", { active_seconds: 240 }),
      now,
    );
    activity = appendLocationActivity(
      activity,
      event("state_selection", "33333333-3333-4333-8333-333333333333", "Maharashtra", "2026-12-04T00:00:00.000Z"),
      now,
    );
    activity = appendLocationActivity(
      activity,
      event("active_time", "33333333-3333-4333-8333-333333333333", "Maharashtra", "2026-12-04T00:10:00.000Z", { active_seconds: 720 }),
      now,
    );

    expect(rankLocationActivity(activity, now)[0]?.state_name).toBe("Maharashtra");
  });

  it("gives a recent school profile visit more weight than a state selection", () => {
    const activity = {
      version: 1 as const,
      events: [
        event("state_selection", "22222222-2222-4222-8222-222222222222", "Karnataka", "2026-12-04T00:00:00.000Z"),
        event("school_profile_view", "33333333-3333-4333-8333-333333333333", "Maharashtra", "2026-12-04T00:00:00.000Z", { school_slug: "sample-school" }),
      ],
    };

    expect(rankLocationActivity(activity, now)[0]?.state_name).toBe("Maharashtra");
  });

  it("prunes activity outside the 60-day window", () => {
    const activity = normalizeLocationActivity(
      {
        version: 1,
        events: [
          event("state_selection", "22222222-2222-4222-8222-222222222222", "Karnataka", "2026-09-01T00:00:00.000Z"),
          event("state_selection", "33333333-3333-4333-8333-333333333333", "Maharashtra", "2026-12-04T00:00:00.000Z"),
        ],
      },
      now,
    );

    expect(activity.events).toHaveLength(1);
    expect(activity.events[0]?.location.state_name).toBe("Maharashtra");
  });

  it("merges active seconds for the same state and day", () => {
    let activity = emptyLocationActivity();
    activity = appendLocationActivity(
      activity,
      event("active_time", "22222222-2222-4222-8222-222222222222", "Karnataka", "2026-12-04T00:00:00.000Z", { active_seconds: 30 }),
      now,
    );
    activity = appendLocationActivity(
      activity,
      event("active_time", "22222222-2222-4222-8222-222222222222", "Karnataka", "2026-12-04T00:01:00.000Z", { active_seconds: 45 }),
      now,
    );

    expect(activity.events).toHaveLength(1);
    expect(activity.events[0]?.active_seconds).toBe(75);
  });

  it("returns recent selected locations once, newest first", () => {
    const activity = {
      version: 1 as const,
      events: [
        event("state_selection", "22222222-2222-4222-8222-222222222222", "Karnataka", "2026-12-03T00:00:00.000Z"),
        event("state_selection", "33333333-3333-4333-8333-333333333333", "Maharashtra", "2026-12-04T00:00:00.000Z"),
        event("state_selection", "22222222-2222-4222-8222-222222222222", "Karnataka", "2026-12-04T01:00:00.000Z"),
      ],
    };

    expect(recentLocationSelections(activity).map((item) => item.location.state_name))
      .toEqual(["Karnataka", "Maharashtra"]);
  });
});
