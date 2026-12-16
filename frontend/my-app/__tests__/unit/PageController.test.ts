import { describe, expect, it } from "vitest";
import { PageController } from "@/controllers/PageController";
import type {
  AboutContent,
  ContentRepository,
  HomeContent,
  TechnologiesContent,
} from "@/models/contentTypes";

describe("PageController", () => {
  it("returns the same Singleton instance on repeated calls", () => {
    const first = PageController.getInstance();
    const second = PageController.getInstance();

    expect(first).toBe(second);
  });

  it("returns home, about, and technologies view models from the default model", () => {
    const controller = PageController.getInstance();

    expect(controller.getHomeViewModel().hero.titleAccent).toBe(
      "Material Design"
    );
    expect(controller.getAboutViewModel().header.title).toBe("O mnie");
    expect(controller.getTechnologiesViewModel().header.title).toBe(
      "Użyte technologie"
    );
  });

  it("delegates to an injected ContentRepository (DIP)", () => {
    const fakeHome: HomeContent = {
      hero: {
        badge: "Badge",
        titlePrefix: "Prefix",
        titleAccent: "Accent",
        descriptionLead: "Lead",
        routeHint: "/about",
        descriptionTail: "Tail",
        actions: [],
      },
      highlights: [],
    };
    const fakeAbout: AboutContent = {
      header: {
        badge: "AboutBadge",
        title: "AboutTitle",
        backHref: "/",
        backLabel: "Back",
      },
      monogram: "AB",
      aboutCardTitle: "Info",
      aboutDescriptionLead: "DescLead",
      aboutRouteCode: "/about",
      aboutDescriptionTail: "DescTail",
      stackCardTitle: "Stack",
      stackChips: ["Next.js"],
    };
    const fakeTechnologies: TechnologiesContent = {
      header: {
        badge: "TechBadge",
        title: "TechTitle",
        backHref: "/",
        backLabel: "Back",
      },
      frameworks: [],
    };

    const mockRepository: ContentRepository = {
      getNavItems: () => [],
      getHomeContent: () => fakeHome,
      getAboutContent: () => fakeAbout,
      getTechnologiesContent: () => fakeTechnologies,
    };

    const controller = new PageController(mockRepository);

    expect(controller.getHomeViewModel()).toBe(fakeHome);
    expect(controller.getAboutViewModel()).toBe(fakeAbout);
    expect(controller.getTechnologiesViewModel()).toBe(fakeTechnologies);
  });
});
