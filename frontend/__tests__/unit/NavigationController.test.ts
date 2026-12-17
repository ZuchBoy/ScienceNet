import { describe, expect, it } from "vitest";
import { NavigationController } from "@/controllers/NavigationController";
import type { ContentRepository } from "@/models/contentTypes";

describe("NavigationController", () => {
  it("returns the same Singleton instance on repeated calls", () => {
    expect(NavigationController.getInstance()).toBe(
      NavigationController.getInstance()
    );
  });

  it("returns the three required navigation entries in order", () => {
    expect(NavigationController.getInstance().getNavItems()).toEqual([
      { href: "/", label: "Strona główna" },
      { href: "/articles", label: "Artykuły" },
      { href: "/technologies", label: "Technologie" },
    ]);
  });

  it("supports dependency injection of a custom ContentRepository", () => {
    const mockRepository: ContentRepository = {
      getNavItems: () => [{ href: "/custom", label: "Własna" }],
      getTechnologiesContent: () => {
        throw new Error("Unused");
      },
    };

    expect(new NavigationController(mockRepository).getNavItems()).toEqual([
      { href: "/custom", label: "Własna" },
    ]);
  });

  it("evaluates active route matching accurately for root and nested paths", () => {
    const controller = NavigationController.getInstance();

    expect(controller.isActiveRoute("/", "/")).toBe(true);
    expect(controller.isActiveRoute("/articles", "/")).toBe(false);
    expect(controller.isActiveRoute("/articles", "/articles")).toBe(true);
    expect(controller.isActiveRoute("/articles/123", "/articles")).toBe(true);
    expect(controller.isActiveRoute("/articles-archive", "/articles")).toBe(
      false
    );
    expect(
      controller.isActiveRoute("/technologies", "/technologies")
    ).toBe(true);
    expect(controller.isActiveRoute("/technologies", "/articles")).toBe(false);
  });
});
