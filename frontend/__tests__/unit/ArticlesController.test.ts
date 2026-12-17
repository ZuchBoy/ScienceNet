import { describe, expect, it, vi } from "vitest";
import {
  ArticlesController,
  type ArticleRepository,
} from "@/controllers/ArticlesController";
import type { Article } from "@/models/ArticleApiClient";

const ARTICLE: Article = {
  id: "507f1f77bcf86cd799439011",
  title: "Orbital mechanics",
  content: "A short article.",
  created_at: "2025-01-01T00:00:00Z",
  updated_at: "2025-01-01T00:00:00Z",
};

describe("ArticlesController", () => {
  it("returns the same Singleton instance", () => {
    expect(ArticlesController.getInstance()).toBe(
      ArticlesController.getInstance()
    );
  });

  it("delegates CRUD operations to its repository", async () => {
    const repository: ArticleRepository = {
      listArticles: vi.fn(async () => [ARTICLE]),
      getArticle: vi.fn(async () => ARTICLE),
      createArticle: vi.fn(async () => ARTICLE),
      updateArticle: vi.fn(async () => ARTICLE),
      deleteArticle: vi.fn(async () => undefined),
    };
    const controller = new ArticlesController(repository);
    const draft = { title: ARTICLE.title, content: ARTICLE.content };

    await expect(controller.listArticles()).resolves.toEqual([ARTICLE]);
    await expect(controller.getArticle(ARTICLE.id)).resolves.toEqual(ARTICLE);
    await expect(controller.createArticle(draft)).resolves.toEqual(ARTICLE);
    await expect(controller.updateArticle(ARTICLE.id, draft)).resolves.toEqual(
      ARTICLE
    );
    await expect(controller.deleteArticle(ARTICLE.id)).resolves.toBeUndefined();

    expect(repository.createArticle).toHaveBeenCalledWith(draft);
    expect(repository.updateArticle).toHaveBeenCalledWith(ARTICLE.id, draft);
    expect(repository.deleteArticle).toHaveBeenCalledWith(ARTICLE.id);
  });

  it("provides field-level validation feedback", () => {
    const controller = new ArticlesController({
      listArticles: async () => [],
      getArticle: async () => ARTICLE,
      createArticle: async () => ARTICLE,
      updateArticle: async () => ARTICLE,
      deleteArticle: async () => undefined,
    });

    expect(controller.validateArticle({ title: "  ", content: "\n" })).toEqual({
      title: "Podaj tytuł artykułu.",
      content: "Podaj treść artykułu.",
    });
    expect(controller.validateArticle({ title: "Title", content: "Body" })).toEqual(
      {}
    );
  });
});
