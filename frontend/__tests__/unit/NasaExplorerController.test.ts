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
      fetchWelcome: async () => ({ message: "Next-gen development course" }),
      search: async () => ({ collection: { items: [] } }),
    };

    const controller = new NasaExplorerController(mockRepo);
    await expect(controller.getBackendStatus()).resolves.toBe(
      "Next-gen development course"
    );
  });

  it("trims query, delegates to repository, and builds polymorphic entries", async () => {
    const capturedQueries: string[] = [];
    const capturedPages: number[] = [];
    const response: RawNasaSearchResponse = {
      collection: {
        metadata: { total_hits: 12 },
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
      search: async (query, page) => {
        capturedQueries.push(query);
        capturedPages.push(page ?? 1);
        return response;
      },
    };

    const controller = new NasaExplorerController(mockRepo);
    const result = await controller.searchMedia("  Supernova  ", 3);

    expect(capturedQueries).toEqual(["Supernova"]);
    expect(capturedPages).toEqual([3]);
    expect(result.entries).toHaveLength(2);
    expect(result.entries[0]).toBeInstanceOf(NasaArticleEntry);
    expect(result.entries[1]).toBeInstanceOf(NasaPictureEntry);
    expect(result.totalHits).toBe(12);
    expect(result.hasNextPage).toBe(false);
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

  it.each([0, -1, 1.5, Number.NaN])(
    "rejects invalid page number %s without requesting NASA",
    async (page) => {
      let searchCalls = 0;
      const mockRepo: NasaRepository = {
        fetchWelcome: async () => ({ message: "OK" }),
        search: async () => {
          searchCalls += 1;
          return { collection: { items: [] } };
        },
      };

      const controller = new NasaExplorerController(mockRepo);
      await expect(controller.searchMedia("Mars", page)).rejects.toThrow(
        "Numer strony musi być większy od zera."
      );
      expect(searchCalls).toBe(0);
    }
  );

  it.each([
    ["string", "5"],
    ["negative", -1],
    ["fractional", 1.5],
    ["unsafe", Number.MAX_SAFE_INTEGER + 1],
  ])("treats %s total-hit metadata as unknown", async (_label, totalHits) => {
    const items = Array.from({ length: 5 }, (_, index) => ({
      data: [
        {
          nasa_id: `NASA-${index + 1}`,
          title: `Title ${index + 1}`,
        },
      ],
    }));
    const mockRepo: NasaRepository = {
      fetchWelcome: async () => ({ message: "OK" }),
      search: async () => ({
        collection: {
          items,
          metadata: { total_hits: totalHits },
        },
      }),
    };

    const result = await new NasaExplorerController(mockRepo).searchMedia("Mars");

    expect(result.totalHits).toBeNull();
    expect(result.hasNextPage).toBe(true);
    expect(result.entries).toHaveLength(5);
  });

  it("preserves a known zero total without offering a next page", async () => {
    const mockRepo: NasaRepository = {
      fetchWelcome: async () => ({ message: "OK" }),
      search: async () => ({
        collection: { items: [], metadata: { total_hits: 0 } },
      }),
    };

    const result = await new NasaExplorerController(mockRepo).searchMedia("Mars");

    expect(result).toEqual({
      entries: [],
      totalHits: 0,
      hasNextPage: false,
    });
  });

  it("returns an empty page when the collection is missing", async () => {
    const mockRepo: NasaRepository = {
      fetchWelcome: async () => ({ message: "OK" }),
      search: async () => ({}),
    };

    const controller = new NasaExplorerController(mockRepo);
    await expect(controller.searchMedia("Mars")).resolves.toEqual({
      entries: [],
      totalHits: null,
      hasNextPage: false,
    });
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
