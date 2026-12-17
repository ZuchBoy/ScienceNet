import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import HomePage from "@/app/page";
import TechnologiesPage from "@/app/technologies/page";
import { NasaExplorerController } from "@/controllers/NasaExplorerController";
import type { NasaRepository } from "@/models/NasaApiClient";
import { TopBarView } from "@/views/components/TopBarView";

let mockedPathname = "/technologies";

vi.mock("next/navigation", () => ({
  usePathname: () => mockedPathname,
}));

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("Application pages integration", () => {
  it("shows exactly the required branded navigation and active route", () => {
    render(<TopBarView />);

    const navigation = screen.getByRole("navigation", {
      name: "Nawigacja główna",
    });
    const links = within(navigation).getAllByRole("link");
    expect(links.map((link) => link.textContent)).toEqual([
      "Strona główna",
      "Artykuły",
      "Technologie",
    ]);
    expect(links.map((link) => link.getAttribute("href"))).toEqual([
      "/",
      "/articles",
      "/technologies",
    ]);
    expect(links[2].className).toContain("bg-primary-container");
    expect(screen.getByRole("link", { name: "ScienceNet" })).toBeDefined();
    expect(screen.queryByText("M3")).toBeNull();
    expect(screen.queryByRole("link", { name: "O mnie" })).toBeNull();
    expect(screen.queryByRole("link", { name: "NASA" })).toBeNull();
  });

  it("renders the existing NASA Explorer on the root route", async () => {
    const search = vi.fn(async () => ({
      collection: {
        items: [
          {
            data: [
              {
                nasa_id: "NASA-ROOT",
                title: "Pozostałość supernowej",
                description: "Opis materiału NASA.",
              },
            ],
          },
        ],
      },
    }));
    const repository: NasaRepository = {
      fetchWelcome: async () => ({ message: "Backend online" }),
      search,
    };
    vi.spyOn(NasaExplorerController, "getInstance").mockReturnValue(
      new NasaExplorerController(repository)
    );

    render(<HomePage />);

    expect(
      await screen.findByRole("heading", {
        name: "Przeglądarka artykułów i zdjęć NASA",
      })
    ).toBeDefined();
    expect(search).not.toHaveBeenCalled();
    fireEvent.change(screen.getByRole("searchbox", { name: "Szukaj w NASA" }), {
      target: { value: "Mars" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Szukaj" }));
    expect(
      await screen.findByRole("heading", { name: "Pozostałość supernowej" })
    ).toBeDefined();
    expect(search).toHaveBeenCalledTimes(1);
    expect(screen.getByText("Backend online")).toBeDefined();
  });

  it("renders technologies grouped by implementation area", () => {
    mockedPathname = "/technologies";
    render(<TechnologiesPage />);

    expect(
      screen.getByRole("heading", { level: 1, name: "Użyte technologie" })
    ).toBeDefined();
    for (const category of [
      "Frontend",
      "Backend",
      "Baza danych",
      "Zewnętrzne API i usługi",
      "Testy i jakość kodu",
    ]) {
      expect(screen.getByRole("heading", { level: 2, name: category })).toBeDefined();
    }
    for (const technology of [
      "Next.js 16.4.6",
      "FastAPI",
      "MongoDB",
      "Groq API",
      "Playwright",
      "ESLint",
    ]) {
      expect(screen.getByRole("heading", { level: 3, name: technology })).toBeDefined();
    }
  });
});
