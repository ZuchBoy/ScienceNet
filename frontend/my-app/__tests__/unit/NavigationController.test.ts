import { describe, expect, it } from "vitest";
import { NavigationController } from "@/controllers/NavigationController";
import type { ContentRepository } from "@/models/contentTypes";

describe("NavigationController", () => {
  it("returns the same Singleton instance on repeated calls", () => {
    const first = NavigationController.getInstance();
    const second = NavigationController.getInstance();

    expect(first).toBe(second);
  });

  it("returns navigation items from the default model", () => {
    const controller = NavigationController.getInstance();

    expect(controller.getNavItems()).toEqual([
      { href: "/", label: "Strona główna" },
      { href: "/about", label: "O mnie" },
      { href: "/technologies", label: "Technologie" },
      { href: "/nasa", label: "NASA" },
      { href: "/articles", label: "Artykuły" },
    ]);
  });

  it("supports dependency injection of a custom ContentRepository", () => {
    const mockRepository: ContentRepository = {
      getNavItems: () => [{ href: "/custom", label: "Własna" }],
      getHomeContent: () => {
        throw new Error("Unused");
      },
      getAboutContent: () => {
        throw new Error("Unused");
      },
      getTechnologiesContent: () => {
        throw new Error("Unused");
      },
    };

    const controller = new NavigationController(mockRepository);
    expect(controller.getNavItems()).toEqual([
      { href: "/custom", label: "Własna" },
    ]);
  });

  it("evaluates active route matching accurately for root and nested paths", () => {
    const controller = NavigationController.getInstance();

    expect(controller.isActiveRoute("/", "/")).toBe(true);
    expect(controller.isActiveRoute("/about", "/")).toBe(false);
    expect(controller.isActiveRoute("//", "/")).toBe(false);
    expect(controller.isActiveRoute("/about", "/about")).toBe(true);
    expect(controller.isActiveRoute("/about/team", "/about")).toBe(true);
    expect(controller.isActiveRoute("/about-us", "/about")).toBe(false);
    expect(controller.isActiveRoute("/technologies", "/technologies")).toBe(true);
    expect(controller.isActiveRoute("/technologies", "/about")).toBe(false);
    expect(controller.isActiveRoute("/articles", "/articles")).toBe(true);
  });
});
