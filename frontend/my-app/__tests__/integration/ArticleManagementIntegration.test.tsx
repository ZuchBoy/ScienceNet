import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ArticlesController,
  type ArticleRepository,
} from "@/controllers/ArticlesController";
import type { Article } from "@/models/ArticleApiClient";
import { ArticleManagementView } from "@/views/ArticleManagementView";

const ARTICLE: Article = {
  id: "507f1f77bcf86cd799439011",
  title: "Orbital mechanics",
  content: "A short article.",
  created_at: "2025-01-01T00:00:00Z",
  updated_at: "2025-01-01T00:00:00Z",
};

afterEach(() => {
  cleanup();
});

describe("ArticleManagementView Integration", () => {
  it("creates, views, edits, and deletes articles", async () => {
    let articles = [ARTICLE];
    let nextId = 2;
    const repository: ArticleRepository = {
      listArticles: vi.fn(async () => articles),
      getArticle: vi.fn(async (id) => {
        const article = articles.find((item) => item.id === id);
        if (!article) {
          throw new Error("Nie znaleziono artykułu.");
        }
        return article;
      }),
      createArticle: vi.fn(async (draft) => {
        const article: Article = {
          ...draft,
          id: String(nextId++),
          created_at: "2025-01-02T00:00:00Z",
          updated_at: "2025-01-02T00:00:00Z",
        };
        articles = [...articles, article];
        return article;
      }),
      updateArticle: vi.fn(async (id, draft) => {
        const article = { ...ARTICLE, ...draft, id };
        articles = articles.map((item) => (item.id === id ? article : item));
        return article;
      }),
      deleteArticle: vi.fn(async (id) => {
        articles = articles.filter((item) => item.id !== id);
      }),
    };

    render(
      <ArticleManagementView controller={new ArticlesController(repository)} />
    );

    expect(await screen.findByRole("heading", { name: ARTICLE.title })).toBeDefined();
    expect(screen.getByText(ARTICLE.content)).toBeDefined();
    fireEvent.click(
      screen.getByRole("button", {
        name: `Zobacz artykuł: ${ARTICLE.title}`,
      })
    );
    const articleDialog = await screen.findByRole("dialog", {
      name: ARTICLE.title,
    });
    expect(await within(articleDialog).findByText(ARTICLE.content)).toBeDefined();
    expect(repository.getArticle).toHaveBeenCalledWith(ARTICLE.id);
    fireEvent.click(screen.getByRole("button", { name: "Zamknij" }));

    fireEvent.click(
      screen.getByRole("button", {
        name: `Edytuj artykuł: ${ARTICLE.title}`,
      })
    );
    const titleInput = screen.getByRole("textbox", { name: "Tytuł artykułu" });
    const contentInput = screen.getByRole("textbox", { name: "Treść artykułu" });
    expect((titleInput as HTMLInputElement).value).toBe(ARTICLE.title);

    fireEvent.change(titleInput, { target: { value: "Updated article" } });
    fireEvent.change(contentInput, { target: { value: "Updated content." } });
    fireEvent.click(screen.getByRole("button", { name: "Zapisz zmiany" }));

    expect(
      await screen.findByRole("heading", { name: "Updated article" })
    ).toBeDefined();
    expect(repository.updateArticle).toHaveBeenCalledWith(ARTICLE.id, {
      title: "Updated article",
      content: "Updated content.",
    });

    fireEvent.click(
      screen.getByRole("button", {
        name: "Usuń artykuł: Updated article",
      })
    );
    await waitFor(() => {
      expect(screen.getByText("Nie masz jeszcze żadnych artykułów.")).toBeDefined();
    });

    fireEvent.change(titleInput, { target: { value: "New article" } });
    fireEvent.change(contentInput, { target: { value: "New content." } });
    fireEvent.click(screen.getByRole("button", { name: "Dodaj artykuł" }));

    expect(
      await screen.findByRole("heading", { name: "New article" })
    ).toBeDefined();
    expect(repository.createArticle).toHaveBeenCalledWith({
      title: "New article",
      content: "New content.",
    });
  });

  it("shows field validation and API failures", async () => {
    const repository: ArticleRepository = {
      listArticles: vi.fn(async () => []),
      getArticle: vi.fn(async () => ARTICLE),
      createArticle: vi.fn(async () => {
        throw new Error("Nie udało się zapisać artykułu.");
      }),
      updateArticle: vi.fn(async () => ARTICLE),
      deleteArticle: vi.fn(async () => undefined),
    };

    render(
      <ArticleManagementView controller={new ArticlesController(repository)} />
    );

    const titleInput = screen.getByRole("textbox", { name: "Tytuł artykułu" });
    const contentInput = screen.getByRole("textbox", { name: "Treść artykułu" });
    fireEvent.change(titleInput, { target: { value: "   " } });
    fireEvent.change(contentInput, { target: { value: "\n" } });
    fireEvent.submit(titleInput.closest("form")!);

    expect(await screen.findByText("Podaj tytuł artykułu.")).toBeDefined();
    expect(screen.getByText("Podaj treść artykułu.")).toBeDefined();
    expect(repository.createArticle).not.toHaveBeenCalled();

    fireEvent.change(titleInput, { target: { value: "Valid title" } });
    fireEvent.change(contentInput, { target: { value: "Valid content" } });
    fireEvent.click(screen.getByRole("button", { name: "Dodaj artykuł" }));

    expect(
      await screen.findByText("Nie udało się zapisać artykułu.")
    ).toBeDefined();
  });

  it("allows retrying after the article list request fails", async () => {
    const listArticles = vi
      .fn<ArticleRepository["listArticles"]>()
      .mockRejectedValueOnce(new Error("Nie udało się pobrać artykułów."))
      .mockResolvedValueOnce([ARTICLE]);
    const repository: ArticleRepository = {
      listArticles,
      getArticle: vi.fn(async () => ARTICLE),
      createArticle: vi.fn(async () => ARTICLE),
      updateArticle: vi.fn(async () => ARTICLE),
      deleteArticle: vi.fn(async () => undefined),
    };

    render(
      <ArticleManagementView controller={new ArticlesController(repository)} />
    );

    expect(
      await screen.findByText("Nie udało się pobrać artykułów.")
    ).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Spróbuj ponownie" }));

    expect(
      await screen.findByRole("heading", { name: ARTICLE.title })
    ).toBeDefined();
    expect(listArticles).toHaveBeenCalledTimes(2);
  });

  it("shows the article loading state until the list request completes", async () => {
    let finishList: ((articles: Article[]) => void) | undefined;
    const repository: ArticleRepository = {
      listArticles: () =>
        new Promise((resolve) => {
          finishList = resolve;
        }),
      getArticle: async () => ARTICLE,
      createArticle: async () => ARTICLE,
      updateArticle: async () => ARTICLE,
      deleteArticle: async () => undefined,
    };

    render(
      <ArticleManagementView controller={new ArticlesController(repository)} />
    );

    expect(screen.getByText("Ładowanie artykułów...")).toBeDefined();
    if (!finishList) {
      throw new Error("Article list request did not start.");
    }
    finishList([ARTICLE]);
    expect(
      await screen.findByRole("heading", { name: ARTICLE.title })
    ).toBeDefined();
  });
});
