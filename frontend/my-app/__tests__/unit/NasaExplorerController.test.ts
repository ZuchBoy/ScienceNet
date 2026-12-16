import { describe, expect, it } from "vitest";
import { NasaExplorerController } from "@/controllers/NasaExplorerController";
import type { NasaRepository } from "@/models/NasaApiClient";
import {
  NasaArticleEntry,
  NasaPictureEntry,
  type RawNasaSearchResponse,
} from "@/models/NasaMediaEntry";

describe("NasaExplorerController", () => {
  it("returns the same Singleton instance on repeated calls", () => {
    const first = NasaExplorerController.getInstance();
    const second = NasaExplorerController.getInstance();

    expect(first).toBeInstanceOf(NasaExplorerController);
    expect(first).toBe(second);
  });

  it("returns backend welcome status message", async () => {
    const mockRepo: NasaRepository = {
      fetchWelcome: async () => ({ message: "Welcome to FastAPI" }),
      search: async () => ({ collection: { items: [] } }),
    };

    const controller = new NasaExplorerController(mockRepo);
    await expect(controller.getBackendStatus()).resolves.toBe(
      "Welcome to FastAPI"
    );
  });

  it("trims query, delegates to repository, and builds polymorphic entries", async () => {
    const capturedQueries: string[] = [];
    const response: RawNasaSearchResponse = {
      collection: {
        items: [
          {
            data: [
              {
                nasa_id: "SN-1",
                title: "Supernova",
                description: "Exploding star",
                date_created: "2025-01-01T00:00:00Z",
                center: "GSFC",
              },
            ],
            links: [{ href: "https://example.com/sn.jpg", rel: "preview" }],
          },
        ],
      },
    };
    const mockRepo: NasaRepository = {
      fetchWelcome: async () => ({ message: "OK" }),
      search: async (query) => {
        capturedQueries.push(query);
        return response;
      },
    };

    const controller = new NasaExplorerController(mockRepo);
    const entries = await controller.searchMedia("  Supernova  ");

    expect(capturedQueries).toEqual(["Supernova"]);
    expect(entries).toHaveLength(2);
    expect(entries[0]).toBeInstanceOf(NasaArticleEntry);
    expect(entries[1]).toBeInstanceOf(NasaPictureEntry);
  });

  it("rejects blank search queries", async () => {
    const mockRepo: NasaRepository = {
      fetchWelcome: async () => ({ message: "OK" }),
      search: async () => ({ collection: { items: [] } }),
    };

    const controller = new NasaExplorerController(mockRepo);
    await expect(controller.searchMedia("   ")).rejects.toThrow(
      "Wpisz frazę wyszukiwania."
    );
  });

  it("returns empty array when collection is missing", async () => {
    const mockRepo: NasaRepository = {
      fetchWelcome: async () => ({ message: "OK" }),
      search: async () => ({}),
    };

    const controller = new NasaExplorerController(mockRepo);
    await expect(controller.searchMedia("Mars")).resolves.toEqual([]);
  });

  it("filters entries polymorphically by kind", () => {
    const controller = NasaExplorerController.getInstance();
    const article = new NasaArticleEntry({
      id: "a1",
      nasaId: "1",
      title: "Article",
      description: "Body",
      dateCreated: "2025-01-01",
      center: "JPL",
    });
    const picture = new NasaPictureEntry({
      id: "p1",
      nasaId: "1",
      title: "Picture",
      description: "Caption",
      dateCreated: "2025-01-01",
      center: "JPL",
      imageUrl: "https://example.com/a.jpg",
    });
    const entries = [article, picture];

    expect(controller.filterEntries(entries, "all")).toEqual([article, picture]);
    expect(controller.filterEntries(entries, "article")).toEqual([article]);
    expect(controller.filterEntries(entries, "picture")).toEqual([picture]);
  });
});
