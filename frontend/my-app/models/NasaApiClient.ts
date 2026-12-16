import type {
  RawNasaSearchResponse,
  WelcomeResponse,
} from "./NasaMediaEntry";

export interface NasaRepository {
  fetchWelcome(): Promise<WelcomeResponse>;
  search(query: string): Promise<RawNasaSearchResponse>;
}

const DEFAULT_API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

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

  public search(query: string): Promise<RawNasaSearchResponse> {
    return this.requestJson<RawNasaSearchResponse>(
      `/search?q=${encodeURIComponent(query)}`
    );
  }
}
