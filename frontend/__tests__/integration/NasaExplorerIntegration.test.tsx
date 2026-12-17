import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { NasaExplorerController } from "@/controllers/NasaExplorerController";
import type { NasaRepository } from "@/models/NasaApiClient";
import { NasaExplorerView } from "@/views/NasaExplorerView";
import type { RawNasaItem, RawNasaSearchResponse } from "@/models/NasaMediaEntry";

afterEach(() => {
  cleanup();
});

function nasaItem(nasaId: string): RawNasaItem {
  return {
    data: [
      {
        nasa_id: nasaId,
        title: `Title ${nasaId}`,
        description: `Description ${nasaId}`,
        date_created: "2025-01-01T00:00:00Z",
        center: "JPL",
      },
    ],
    links: [{ href: `https://images.example.test/${nasaId}.jpg`, rel: "preview" }],
  };
}

function searchResponse(
  items: readonly RawNasaItem[],
  totalHits?: number
): RawNasaSearchResponse {
  return {
    collection: {
      items,
      ...(totalHits === undefined ? {} : { metadata: { total_hits: totalHits } }),
    },
  };
}

function createMockController(
  search: NasaRepository["search"] = vi.fn(async () =>
    searchResponse([nasaItem("NASA-1")], 1)
  )
) {
  const repository: NasaRepository = {
    fetchWelcome: async () => ({ message: "Backend online" }),
    search,
  };
  return {
    controller: new NasaExplorerController(repository),
    search: repository.search,
  };
}

describe("NasaExplorerView Integration", () => {
  it("starts with an empty query and does not search automatically", async () => {
    const { controller, search } = createMockController();
    render(<NasaExplorerView controller={controller} />);

    await screen.findByText("Backend online");

    expect(
      (screen.getByRole("searchbox", { name: /Szukaj w NASA/i }) as HTMLInputElement)
        .value
    ).toBe("");
    expect(search).not.toHaveBeenCalled();
    expect(screen.queryAllByRole("article")).toHaveLength(0);
  });

  it("validates blank queries and submits a trimmed query exactly once", async () => {
    const { controller, search } = createMockController();
    render(<NasaExplorerView controller={controller} />);
    const input = screen.getByRole("searchbox", { name: /Szukaj w NASA/i });
    const button = screen.getByRole("button", { name: "Szukaj" });

    fireEvent.change(input, { target: { value: "   " } });
    fireEvent.click(button);
    expect((await screen.findByRole("alert")).textContent).toContain(
      "Wpisz frazę wyszukiwania."
    );
    expect(search).not.toHaveBeenCalled();

    fireEvent.change(input, { target: { value: "  Mars  " } });
    fireEvent.click(button);
    await screen.findByRole("heading", { name: "Title NASA-1" });

    expect(search).toHaveBeenCalledTimes(1);
    expect(search).toHaveBeenCalledWith("Mars", 1, 5);
  });

  it("shows a spinner and blocks duplicate submissions until the request finishes", async () => {
    let finishSearch:
      | ((response: RawNasaSearchResponse) => void)
      | undefined;
    const search = vi.fn(
      () =>
        new Promise<RawNasaSearchResponse>((resolve) => {
          finishSearch = resolve;
        })
    );
    const { controller } = createMockController(search);
    render(<NasaExplorerView controller={controller} />);

    fireEvent.change(screen.getByRole("searchbox", { name: /Szukaj w NASA/i }), {
      target: { value: "Mars" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Szukaj" }));

    const searchingButton = await screen.findByRole("button", {
      name: "Wyszukiwanie...",
    });
    expect((searchingButton as HTMLButtonElement).disabled).toBe(true);
    fireEvent.submit(searchingButton.closest("form")!);
    fireEvent.keyDown(
      screen.getByRole("searchbox", { name: /Szukaj w NASA/i }),
      { key: "Enter", code: "Enter" }
    );
    expect(search).toHaveBeenCalledTimes(1);

    if (!finishSearch) {
      throw new Error("NASA search did not start.");
    }
    finishSearch(searchResponse([nasaItem("NASA-1")], 1));
    await screen.findByRole("button", { name: "Szukaj" });
    expect((screen.getByRole("button", { name: "Szukaj" }) as HTMLButtonElement).disabled)
      .toBe(false);
  });

  it("restores the search button and shows an error when a request fails", async () => {
    const search = vi.fn(async () => {
      throw new Error("Błąd HTTP: 502");
    });
    const { controller } = createMockController(search);
    render(<NasaExplorerView controller={controller} />);

    fireEvent.change(screen.getByRole("searchbox", { name: /Szukaj w NASA/i }), {
      target: { value: "Mars" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Szukaj" }));

    expect((await screen.findByRole("alert")).textContent).toContain(
      "Błąd HTTP: 502"
    );
    await waitFor(() => {
      expect(
        (screen.getByRole("button", { name: "Szukaj" }) as HTMLButtonElement).disabled
      ).toBe(false);
    });
  });

  it("preserves article and picture actions while showing one card per NASA result", async () => {
    const { controller } = createMockController(async () =>
      searchResponse(
        [
          {
            ...nasaItem("SN-1987A"),
            data: [
              {
                nasa_id: "SN-1987A",
                title: "Supernova 1987A",
                description: "Detailed article about the explosion.",
                date_created: "2024-02-10T12:00:00Z",
                center: "STScI",
              },
            ],
          },
        ],
        1
      )
    );
    render(<NasaExplorerView controller={controller} />);
    fireEvent.change(screen.getByRole("searchbox", { name: /Szukaj w NASA/i }), {
      target: { value: "Supernova" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Szukaj" }));

    const resultCard = await screen.findByRole("article");
    expect(screen.getAllByRole("article")).toHaveLength(1);
    expect(resultCard.querySelector("img")?.getAttribute("loading")).toBe("lazy");
    fireEvent.click(
      screen.getByRole("button", { name: "Czytaj artykuł" })
    );
    expect(screen.getByRole("dialog").textContent).toContain(
      "Detailed article about the explosion."
    );
    fireEvent.click(screen.getByRole("button", { name: "Zamknij" }));

    fireEvent.click(screen.getByRole("button", { name: "Zdjęcia" }));
    fireEvent.click(screen.getByRole("button", { name: "Zobacz zdjęcie" }));
    expect(screen.getByRole("dialog").querySelector("img")?.getAttribute("src")).toBe(
      "https://images.example.test/SN-1987A.jpg"
    );
  });

  it("retrieves five server-paginated results and navigates without changing the query", async () => {
    const search = vi.fn(async (_query: string, page = 1) =>
      page === 1
        ? searchResponse(
            Array.from({ length: 5 }, (_, index) => nasaItem(`NASA-${index + 1}`)),
            7
          )
        : searchResponse([nasaItem("NASA-6"), nasaItem("NASA-7")], 7)
    );
    const { controller } = createMockController(search);
    render(<NasaExplorerView controller={controller} />);
    const input = screen.getByRole("searchbox", { name: /Szukaj w NASA/i });
    fireEvent.change(input, { target: { value: "Mars" } });
    fireEvent.click(screen.getByRole("button", { name: "Szukaj" }));

    await screen.findByText("Strona 1 z 2");
    expect(screen.getAllByRole("article")).toHaveLength(5);
    const firstPageIds = screen
      .getAllByRole("article")
      .map((card) => card.textContent?.match(/NASA-\d+/)?.[0]);
    expect(firstPageIds).toEqual([
      "NASA-1",
      "NASA-2",
      "NASA-3",
      "NASA-4",
      "NASA-5",
    ]);
    expect(search).toHaveBeenLastCalledWith("Mars", 1, 5);
    expect(
      (screen.getByRole("button", { name: "Poprzednia strona" }) as HTMLButtonElement)
        .disabled
    ).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: "Następna strona" }));
    await screen.findByText("Strona 2 z 2");
    expect(screen.getAllByRole("article")).toHaveLength(2);
    const secondPageIds = screen
      .getAllByRole("article")
      .map((card) => card.textContent?.match(/NASA-\d+/)?.[0]);
    expect(secondPageIds).toEqual(["NASA-6", "NASA-7"]);
    expect(new Set([...firstPageIds, ...secondPageIds]).size).toBe(7);
    expect(search).toHaveBeenLastCalledWith("Mars", 2, 5);
    expect(
      (screen.getByRole("button", { name: "Następna strona" }) as HTMLButtonElement)
        .disabled
    ).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: "Poprzednia strona" }));
    await screen.findByText("Strona 1 z 2");
    expect(screen.getAllByRole("article")).toHaveLength(5);
    expect(search).toHaveBeenLastCalledWith("Mars", 1, 5);
  });

  it("resets pagination on a new search and handles unknown totals and empty pages", async () => {
    const search = vi.fn(async (query: string, page = 1) => {
      if (query === "Mars") {
        return page === 1
          ? searchResponse(
              Array.from({ length: 5 }, (_, index) => nasaItem(`MARS-${index + 1}`))
            )
          : searchResponse([]);
      }
      return searchResponse([nasaItem("JUPITER-1")], 1);
    });
    const { controller } = createMockController(search);
    render(<NasaExplorerView controller={controller} />);
    const input = screen.getByRole("searchbox", { name: /Szukaj w NASA/i });

    fireEvent.change(input, { target: { value: "Mars" } });
    fireEvent.click(screen.getByRole("button", { name: "Szukaj" }));
    await screen.findByText("Strona 1");
    expect(screen.getByRole("button", { name: "Następna strona" })).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Następna strona" }));
    await screen.findByText("Nie znaleziono wyników dla tego zapytania.");
    expect(
      (screen.getByRole("button", { name: "Następna strona" }) as HTMLButtonElement)
        .disabled
    ).toBe(true);

    fireEvent.change(input, { target: { value: "Jupiter" } });
    fireEvent.click(screen.getByRole("button", { name: "Szukaj" }));
    await screen.findByText("Strona 1 z 1");
    expect(search).toHaveBeenLastCalledWith("Jupiter", 1, 5);
    expect(screen.getAllByRole("article")).toHaveLength(1);
  });

  it("prevents duplicate page requests and keeps current results after a page error", async () => {
    let finishPage:
      | ((response: RawNasaSearchResponse) => void)
      | undefined;
    const search = vi.fn((_query: string, page = 1) => {
      if (page === 1) {
        return Promise.resolve(
          searchResponse(
            Array.from({ length: 5 }, (_, index) => nasaItem(`NASA-${index + 1}`)),
            10
          )
        );
      }
      if (page === 2) {
        return new Promise<RawNasaSearchResponse>((resolve) => {
          finishPage = resolve;
        });
      }
      return Promise.reject(new Error("Page not available"));
    });
    const { controller } = createMockController(search);
    render(<NasaExplorerView controller={controller} />);

    fireEvent.change(screen.getByRole("searchbox", { name: /Szukaj w NASA/i }), {
      target: { value: "Mars" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Szukaj" }));
    await screen.findByText("Strona 1 z 2");
    fireEvent.click(screen.getByRole("button", { name: "Następna strona" }));
    await screen.findByText("Wczytywanie strony...");

    fireEvent.click(screen.getByRole("button", { name: "Następna strona" }));
    fireEvent.submit(
      screen.getByRole("button", { name: "Szukaj" }).closest("form")!
    );
    expect(search).toHaveBeenCalledTimes(2);
    expect(search).toHaveBeenLastCalledWith("Mars", 2, 5);

    if (!finishPage) {
      throw new Error("Page request did not start.");
    }
    finishPage(searchResponse([nasaItem("NASA-6")], 10));
    await screen.findByText("Strona 2 z 2");

    fireEvent.click(screen.getByRole("button", { name: "Poprzednia strona" }));
    await screen.findByText("Strona 1 z 2");
    search.mockImplementation(async (_query, page = 1) => {
      if (page === 2) {
        throw new Error("Page unavailable");
      }
      return searchResponse(
        Array.from({ length: 5 }, (_, index) => nasaItem(`NASA-${index + 1}`)),
        10
      );
    });
    fireEvent.click(screen.getByRole("button", { name: "Następna strona" }));

    expect((await screen.findByRole("alert")).textContent).toContain(
      "Page unavailable"
    );
    expect(screen.getByText("Strona 1 z 2")).toBeDefined();
    expect(screen.getAllByRole("article")).toHaveLength(5);
  });
});
