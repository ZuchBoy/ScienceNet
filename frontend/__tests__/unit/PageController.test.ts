import { describe, expect, it } from "vitest";
import { PageController } from "@/controllers/PageController";
import type {
  ContentRepository,
  TechnologiesContent,
} from "@/models/contentTypes";

describe("PageController", () => {
  it("returns the same Singleton instance on repeated calls", () => {
    expect(PageController.getInstance()).toBe(PageController.getInstance());
  });

  it("returns technologies content from the default model", () => {
    expect(
      PageController.getInstance().getTechnologiesViewModel().header.title
    ).toBe("Użyte technologie");
  });

  it("delegates to an injected ContentRepository", () => {
    const fakeTechnologies: TechnologiesContent = {
      header: {
        badge: "TechBadge",
        title: "TechTitle",
        backHref: "/",
        backLabel: "Back",
      },
      categories: [],
    };
    const mockRepository: ContentRepository = {
      getNavItems: () => [],
      getTechnologiesContent: () => fakeTechnologies,
    };

    expect(
      new PageController(mockRepository).getTechnologiesViewModel()
    ).toBe(fakeTechnologies);
  });
});
