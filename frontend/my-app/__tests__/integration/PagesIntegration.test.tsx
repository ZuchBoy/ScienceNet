import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import HomePage from "@/app/page";
import AboutPage from "@/app/about/page";
import TechnologiesPage from "@/app/technologies/page";
import { TopBarView } from "@/views/components/TopBarView";

let mockedPathname = "/";

vi.mock("next/navigation", () => ({
  usePathname: () => mockedPathname,
}));

afterEach(() => {
  cleanup();
});

describe("MVC Pages Integration", () => {
  it("renders TopBarView with active styling for the current route", () => {
    mockedPathname = "/technologies";
    render(<TopBarView />);

    const homeLink = screen.getByRole("link", { name: "Strona główna" });
    const aboutLink = screen.getByRole("link", { name: "O mnie" });
    const techLink = screen.getByRole("link", { name: "Technologie" });
    const articlesLink = screen.getByRole("link", { name: "Artykuły" });

    expect(homeLink.getAttribute("href")).toBe("/");
    expect(aboutLink.getAttribute("href")).toBe("/about");
    expect(techLink.getAttribute("href")).toBe("/technologies");
    expect(articlesLink.getAttribute("href")).toBe("/articles");

    expect(techLink.className).toContain("bg-primary-container");
    expect(articlesLink.className).not.toContain("bg-primary-container");
    expect(aboutLink.className).not.toContain("bg-primary-container");
  });

  it("renders HomePage with Material Design heading, /about CTA, and 3 highlights", () => {
    render(<HomePage />);

    expect(
      screen.getByRole("heading", { level: 1 }).textContent
    ).toContain("Material Design");

    const aboutCta = screen.getByRole("link", { name: /O mnie/i });
    expect(aboutCta.getAttribute("href")).toBe("/about");

    const docsLink = screen.getByRole("link", { name: "Dokumentacja Next.js" });
    expect(docsLink.getAttribute("target")).toBe("_blank");
    expect(docsLink.getAttribute("rel")).toBe("noopener noreferrer");

    expect(screen.getAllByRole("article")).toHaveLength(3);
  });

  it("renders AboutPage with Polish heading and link back to home", () => {
    render(<AboutPage />);

    expect(
      screen.getByRole("heading", { level: 1, name: "O mnie" })
    ).toBeDefined();
    expect(screen.getByText("OM")).toBeDefined();
    expect(screen.getByText("/about")).toBeDefined();

    const backLink = screen.getByRole("link", { name: /Strona główna/i });
    expect(backLink.getAttribute("href")).toBe("/");
  });

  it("renders TechnologiesPage with all frameworks and single-sentence descriptions", () => {
    render(<TechnologiesPage />);

    expect(
      screen.getByRole("heading", { level: 1, name: "Użyte technologie" })
    ).toBeDefined();
    expect(screen.getByText("Next.js 16")).toBeDefined();
    expect(screen.getByText("React 19")).toBeDefined();
    expect(screen.getByText("Tailwind CSS 4")).toBeDefined();

    const backLink = screen.getByRole("link", { name: /Strona główna/i });
    expect(backLink.getAttribute("href")).toBe("/");
  });
});
