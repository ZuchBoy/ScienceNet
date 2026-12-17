import type {
  RawNasaSearchResponse,
  WelcomeResponse,
} from "./NasaMediaEntry";
import { DEFAULT_API_BASE_URL } from "./apiConfig";

export interface NasaRepository {
  fetchWelcome(): Promise<WelcomeResponse>;
  search(
    query: string,
    page?: number,
    pageSize?: number
  ): Promise<RawNasaSearchResponse>;
}

export const NASA_RESULTS_PER_PAGE = 5;

/**
 * Singleton HTTP client communicating with the FastAPI NASA backend.
 */
export class NasaApiClient implements NasaRepository {
  private static instance: NasaApiClient | null = null;

  public constructor(
    private readonly baseUrl: string = DEFAULT_API_BASE_URL,
    private readonly fetchImpl: typeof fetch = globalThis.fetch.bind(globalThis)
  ) {}

  public static getInstance(): NasaApiClient {
    if (NasaApiClient.instance === null) {
      NasaApiClient.instance = new NasaApiClient();
    }
    return NasaApiClient.instance;
  }

  private async requestJson<T>(path: string): Promise<T> {
    const response = await this.fetchImpl(`${this.baseUrl}${path}`);
    if (!response.ok) {
      throw new Error(`Błąd HTTP: ${response.status}`);
    }
    return (await response.json()) as T;
  }

  public fetchWelcome(): Promise<WelcomeResponse> {
    return this.requestJson<WelcomeResponse>("/");
  }

  public search(
    query: string,
    page?: number,
    pageSize?: number
  ): Promise<RawNasaSearchResponse> {
    const params = [`q=${encodeURIComponent(query)}`];
    if (page !== undefined) {
      params.push(`page=${page}`);
    }
    if (pageSize !== undefined) {
      params.push(`page_size=${pageSize}`);
    }
    return this.requestJson<RawNasaSearchResponse>(`/search?${params.join("&")}`);
  }
}
