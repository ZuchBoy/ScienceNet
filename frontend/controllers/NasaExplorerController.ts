import {
  NASA_RESULTS_PER_PAGE,
  NasaApiClient,
  type NasaRepository,
} from "@/models/NasaApiClient";
import {
  NasaMediaFactory,
  type MediaFilter,
  type NasaMediaEntry,
} from "@/models/NasaMediaEntry";

/**
 * Singleton controller orchestrating NASA API searches and polymorphic filtering.
 */
export class NasaExplorerController {
  private static instance: NasaExplorerController | null = null;

  public constructor(
    private readonly repository: NasaRepository = NasaApiClient.getInstance(),
    private readonly factory: NasaMediaFactory = NasaMediaFactory.getInstance()
  ) {}

  public static getInstance(): NasaExplorerController {
    if (NasaExplorerController.instance === null) {
      NasaExplorerController.instance = new NasaExplorerController();
    }
    return NasaExplorerController.instance;
  }

  public async getBackendStatus(): Promise<string> {
    const response = await this.repository.fetchWelcome();
    return response.message;
  }

  public async searchMedia(
    query: string,
    page = 1
  ): Promise<{
    entries: NasaMediaEntry[];
    totalHits: number | null;
    hasNextPage: boolean;
  }> {
    const normalized = query.trim();
    if (!normalized) {
      throw new Error("Wpisz frazę wyszukiwania.");
    }
    if (!Number.isInteger(page) || page < 1) {
      throw new Error("Numer strony musi być większy od zera.");
    }
    const raw = await this.repository.search(
      normalized,
      page,
      NASA_RESULTS_PER_PAGE
    );
    const items = raw.collection?.items ?? [];
    const totalHits = raw.collection?.metadata?.total_hits;
    return {
      entries: this.factory.createEntries(items),
      totalHits:
        typeof totalHits === "number" &&
        Number.isSafeInteger(totalHits) &&
        totalHits >= 0
          ? totalHits
          : null,
      hasNextPage: items.length >= NASA_RESULTS_PER_PAGE,
    };
  }

  public filterEntries(
    entries: readonly NasaMediaEntry[],
    filter: MediaFilter
  ): NasaMediaEntry[] {
    if (filter === "all") {
      return [...entries];
    }
    return entries.filter((entry) => entry.getKind() === filter);
  }
}
