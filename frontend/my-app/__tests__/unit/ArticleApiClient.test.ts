import { describe, expect, it } from "vitest";
import {
  ArticleApiClient,
  type Article,
} from "@/models/ArticleApiClient";

const ARTICLE: Article = {
  id: "507f1f77bcf86cd799439011",
  title: "Orbital mechanics",
  content: "A short article.",
  created_at: "2025-01-01T00:00:00Z",
  updated_at: "2025-01-01T00:00:00Z",
};

describe("ArticleApiClient", () => {
  it("returns the same Singleton instance", () => {
    expect(ArticleApiClient.getInstance()).toBe(ArticleApiClient.getInstance());
  });

  it("lists and creates articles through the FastAPI endpoints", async () => {
    const calls: { url: string; init?: RequestInit }[] = [];
    const fetchImpl: typeof fetch = async (input, init) => {
      calls.push({ url: String(input), init });
      return new Response(
        JSON.stringify(calls.length === 1 ? [ARTICLE] : ARTICLE),
        { status: calls.length === 1 ? 200 : 201 }
      );
    };
    const client = new ArticleApiClient("http://api.test", fetchImpl);

    await expect(client.listArticles()).resolves.toEqual([ARTICLE]);
    await expect(
      client.createArticle({ title: ARTICLE.title, content: ARTICLE.content })
    ).resolves.toEqual(ARTICLE);

    expect(calls.map(({ url }) => url)).toEqual([
      "http://api.test/articles",
      "http://api.test/articles",
    ]);
    expect(calls[0].init?.method ?? "GET").toBe("GET");
    expect(calls[1].init?.method).toBe("POST");
    expect(calls[1].init?.body).toBe(
      JSON.stringify({ title: ARTICLE.title, content: ARTICLE.content })
    );
  });

  it("updates and deletes a specific article", async () => {
    const calls: { url: string; init?: RequestInit }[] = [];
    const fetchImpl: typeof fetch = async (input, init) => {
      calls.push({ url: String(input), init });
      if (init?.method === "DELETE") {
        return new Response(null, { status: 204 });
      }
      return new Response(JSON.stringify(ARTICLE), { status: 200 });
    };
    const client = new ArticleApiClient("http://api.test", fetchImpl);

    await expect(client.getArticle(ARTICLE.id)).resolves.toEqual(ARTICLE);
    await expect(
      client.updateArticle(ARTICLE.id, {
        title: ARTICLE.title,
        content: ARTICLE.content,
      })
    ).resolves.toEqual(ARTICLE);
    await expect(client.deleteArticle(ARTICLE.id)).resolves.toBeUndefined();

    expect(calls.map(({ url }) => url)).toEqual([
      `http://api.test/articles/${ARTICLE.id}`,
      `http://api.test/articles/${ARTICLE.id}`,
      `http://api.test/articles/${ARTICLE.id}`,
    ]);
    expect(calls[0].init?.method ?? "GET").toBe("GET");
    expect(calls[1].init?.method).toBe("PUT");
    expect(calls[2].init?.method).toBe("DELETE");
  });

  it("surfaces API validation details", async () => {
    const fetchImpl: typeof fetch = async () =>
      new Response(
        JSON.stringify({
          detail: [{ msg: "Article title must not be blank." }],
        }),
        { status: 422 }
      );
    const client = new ArticleApiClient("http://api.test", fetchImpl);

    await expect(client.listArticles()).rejects.toThrow(
      "Article title must not be blank."
    );
  });
});
