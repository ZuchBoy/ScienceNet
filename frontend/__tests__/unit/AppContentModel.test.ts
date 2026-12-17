import { describe, expect, it } from "vitest";
import { AppContentModel } from "@/models/AppContentModel";

describe("AppContentModel", () => {
  it("returns the same Singleton instance on repeated calls", () => {
    expect(AppContentModel.getInstance()).toBe(AppContentModel.getInstance());
  });

  it("provides the three main navigation entries in the required order", () => {
    expect(AppContentModel.getInstance().getNavItems()).toEqual([
      { href: "/", label: "Strona główna" },
      { href: "/articles", label: "Artykuły" },
      { href: "/technologies", label: "Technologie" },
    ]);
  });

  it("lists the technologies used by the current application", () => {
    const { categories } = AppContentModel.getInstance().getTechnologiesContent();

    expect(categories.map((category) => category.name)).toEqual([
      "Frontend",
      "Backend",
      "Baza danych",
      "Zewnętrzne API i usługi",
      "Testy i jakość kodu",
    ]);

    const names = categories.flatMap((category) =>
      category.items.map((technology) => technology.name)
    );
    expect(names).toEqual(
      expect.arrayContaining([
        "Next.js 16.4.6",
        "React 19.3.0",
        "TypeScript",
        "Tailwind CSS 4.3.3",
        "Material Design 3",
        "Python",
        "FastAPI",
        "Pydantic",
        "HTTPX",
        "MongoDB",
        "NASA Image and Video Library API",
        "Groq API",
        "pytest",
        "Vitest",
        "Playwright",
        "Black",
        "Flake8",
        "ESLint",
      ])
    );
    expect(
      categories.flatMap((category) => category.items).every(
        ({ role, description }) => Boolean(role.trim() && description.trim())
      )
    ).toBe(true);
  });
});
