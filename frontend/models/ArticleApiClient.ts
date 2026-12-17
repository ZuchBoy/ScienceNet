import { DEFAULT_API_BASE_URL } from "./apiConfig";

export interface Article {
  readonly id: string;
  readonly title: string;
  readonly content: string;
  readonly created_at: string;
  readonly updated_at: string;
}

export interface ArticleDraft {
  readonly title: string;
  readonly content: string;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function getErrorDetail(payload: unknown): string | undefined {
  if (!isRecord(payload)) {
    return undefined;
  }

  const { detail } = payload;
  if (typeof detail === "string") {
    return detail;
  }

  if (Array.isArray(detail)) {
    const messages = detail.flatMap((item) =>
      isRecord(item) && typeof item.msg === "string" ? [item.msg] : []
    );
    return messages.length > 0 ? messages.join(" ") : undefined;
  }

  return undefined;
}

export class ArticleApiClient {
  private static instance: ArticleApiClient | null = null;

  public constructor(
    private readonly baseUrl: string = DEFAULT_API_BASE_URL,
    private readonly fetchImpl: typeof fetch = globalThis.fetch.bind(globalThis)
  ) {}

  public static getInstance(): ArticleApiClient {
    if (ArticleApiClient.instance === null) {
      ArticleApiClient.instance = new ArticleApiClient();
    }
    return ArticleApiClient.instance;
  }

  private async request(path: string, init?: RequestInit): Promise<Response> {
    const response = await this.fetchImpl(`${this.baseUrl}${path}`, init);
    if (!response.ok) {
      let message = `Błąd HTTP: ${response.status}`;
      try {
        message = getErrorDetail(await response.json()) ?? message;
      } catch (error) {
        if (!(error instanceof SyntaxError)) {
          throw error;
        }
      }
      throw new Error(message);
    }
    return response;
  }

  public async listArticles(): Promise<Article[]> {
    const response = await this.request("/articles");
    return (await response.json()) as Article[];
  }

  public async getArticle(articleId: string): Promise<Article> {
    const response = await this.request(
      `/articles/${encodeURIComponent(articleId)}`
    );
    return (await response.json()) as Article;
  }

  public async createArticle(draft: ArticleDraft): Promise<Article> {
    const response = await this.request("/articles", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(draft),
    });
    return (await response.json()) as Article;
  }

  public async updateArticle(
    articleId: string,
    draft: ArticleDraft
  ): Promise<Article> {
    const response = await this.request(
      `/articles/${encodeURIComponent(articleId)}`,
      {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(draft),
      }
    );
    return (await response.json()) as Article;
  }

  public async deleteArticle(articleId: string): Promise<void> {
    await this.request(`/articles/${encodeURIComponent(articleId)}`, {
      method: "DELETE",
    });
  }
}
