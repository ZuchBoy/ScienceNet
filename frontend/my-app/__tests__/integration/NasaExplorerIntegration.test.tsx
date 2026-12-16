import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { NasaExplorerController } from "@/controllers/NasaExplorerController";
import type { NasaRepository } from "@/models/NasaApiClient";
import { NasaExplorerView } from "@/views/NasaExplorerView";

afterEach(() => {
  cleanup();
});

describe("NasaExplorerView Integration", () => {
  function createMockController() {
    const repo: NasaRepository = {
      fetchWelcome: async () => ({ message: "Welcome to FastAPI" }),
      search: async (query) => ({
        collection: {
          items: [
            {
              data: [
                {
                  nasa_id: "SN-1987A",
                  title: `${query} 1987A`,
                  description: "Detailed article about the Supernova explosion.",
                  date_created: "2024-02-10T12:00:00Z",
                  center: "STScI",
                },
              ],
              links: [
                {
                  href: "https://images-assets.nasa.gov/supernova.jpg",
                  rel: "preview",
                },
              ],
            },
          ],
        },
      }),
    };
    return new NasaExplorerController(repo);
  }

  it("loads backend status, searches Supernova, filters, and opens article and picture modals", async () => {
    const controller = createMockController();
    render(<NasaExplorerView controller={controller} />);

    await waitFor(() => {
      expect(screen.getByText("Welcome to FastAPI")).toBeDefined();
    });

    await waitFor(() => {
      expect(screen.getAllByRole("article")).toHaveLength(2);
    });

    // Open Article Modal
    fireEvent.click(screen.getByRole("button", { name: "Czytaj artykuł" }));
    const articleDialog = screen.getByRole("dialog");
    expect(articleDialog.textContent).toContain(
      "Detailed article about the Supernova explosion."
    );
    fireEvent.click(screen.getByRole("button", { name: "Zamknij" }));
    expect(screen.queryByRole("dialog")).toBeNull();

    // Filter to Pictures only and open Picture Modal
    fireEvent.click(screen.getByRole("button", { name: "Zdjęcia" }));
    expect(screen.getAllByRole("article")).toHaveLength(1);

    fireEvent.click(screen.getByRole("button", { name: "Zobacz zdjęcie" }));
    const pictureDialog = screen.getByRole("dialog");
    const img = pictureDialog.querySelector("img");
    expect(img?.getAttribute("src")).toBe(
      "https://images-assets.nasa.gov/supernova.jpg"
    );
    expect(img?.getAttribute("alt")).toBe("Supernova 1987A");

    fireEvent.click(screen.getByRole("button", { name: "Zamknij" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("shows validation error when submitting an empty query", async () => {
    const controller = createMockController();
    render(<NasaExplorerView controller={controller} />);

    const input = screen.getByRole("searchbox", { name: /Szukaj w NASA/i });
    fireEvent.change(input, { target: { value: "   " } });
    fireEvent.submit(input.closest("form")!);

    await waitFor(() => {
      expect(screen.getByRole("alert").textContent).toContain(
        "Wpisz frazę wyszukiwania."
      );
    });
  });
});
