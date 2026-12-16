import { expect, test } from "@playwright/test";

interface ArticleRecord {
  id: string;
  title: string;
  content: string;
  created_at: string;
  updated_at: string;
}

test.describe("Manual articles E2E", () => {
  test("navigates and completes article CRUD without a full page reload", async ({
    page,
  }) => {
    let articles: ArticleRecord[] = [];
    let nextId = 1;
    await page.route("http://127.0.0.1:8000/articles**", async (route) => {
      const request = route.request();
      const path = new URL(request.url()).pathname;
      const now = "2025-01-02T00:00:00Z";

      if (path === "/articles" && request.method() === "GET") {
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify(articles),
        });
        return;
      }

      if (path === "/articles" && request.method() === "POST") {
        const draft = request.postDataJSON() as {
          title: string;
          content: string;
        };
        const article: ArticleRecord = {
          ...draft,
          id: String(nextId++),
          created_at: now,
          updated_at: now,
        };
        articles = [...articles, article];
        await route.fulfill({
          status: 201,
          contentType: "application/json",
          body: JSON.stringify(article),
        });
        return;
      }

      const articleId = path.split("/").pop();
      const existing = articles.find((article) => article.id === articleId);
      if (request.method() === "GET" && existing) {
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify(existing),
        });
        return;
      }

      if (request.method() === "PUT" && existing) {
        const draft = request.postDataJSON() as {
          title: string;
          content: string;
        };
        const updated: ArticleRecord = { ...existing, ...draft, updated_at: now };
        articles = articles.map((article) =>
          article.id === articleId ? updated : article
        );
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify(updated),
        });
        return;
      }

      if (request.method() === "DELETE" && existing) {
        articles = articles.filter((article) => article.id !== articleId);
        await route.fulfill({ status: 204, body: "" });
        return;
      }

      await route.fulfill({ status: 404, body: "Not found" });
    });

    let documentNavigations = 0;
    page.on("request", (request) => {
      if (
        request.isNavigationRequest() &&
        request.resourceType() === "document"
      ) {
        documentNavigations += 1;
      }
    });

    await page.goto("/");
    await page
      .getByRole("navigation", { name: "Nawigacja główna" })
      .getByRole("link", { name: "Artykuły" })
      .click();
    await expect(page).toHaveURL(/\/articles$/);
    await expect(
      page.getByRole("heading", { name: "Moje artykuły" })
    ).toBeVisible();
    expect(documentNavigations).toBe(1);

    await page.getByLabel("Tytuł artykułu").fill("Orbital mechanics");
    await page.getByLabel("Treść artykułu").fill("A short article.");
    await page.getByRole("button", { name: "Dodaj artykuł" }).click();
    await expect(
      page.getByRole("heading", { name: "Orbital mechanics" })
    ).toBeVisible();
    await expect(page.getByText("A short article.")).toBeVisible();
    await page
      .getByRole("button", {
        name: "Zobacz artykuł: Orbital mechanics",
      })
      .click();
    await expect(
      page.getByRole("dialog", { name: "Orbital mechanics" })
    ).toContainText("A short article.");
    await page.getByRole("button", { name: "Zamknij" }).click();

    await page
      .getByRole("button", { name: "Edytuj artykuł: Orbital mechanics" })
      .click();
    await page.getByLabel("Tytuł artykułu").fill("Updated orbital mechanics");
    await page.getByRole("button", { name: "Zapisz zmiany" }).click();
    await expect(
      page.getByRole("heading", { name: "Updated orbital mechanics" })
    ).toBeVisible();

    await page
      .getByRole("button", {
        name: "Usuń artykuł: Updated orbital mechanics",
      })
      .click();
    await expect(
      page.getByText("Nie masz jeszcze żadnych artykułów.")
    ).toBeVisible();
  });

  test("shows validation feedback for whitespace-only article fields", async ({
    page,
  }) => {
    await page.route("http://127.0.0.1:8000/articles**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([]),
      });
    });

    await page.goto("/articles");
    await page.getByLabel("Tytuł artykułu").fill("   ");
    await page.getByLabel("Treść artykułu").fill("   ");
    await page.getByRole("button", { name: "Dodaj artykuł" }).click();

    await expect(page.getByText("Podaj tytuł artykułu.")).toBeVisible();
    await expect(page.getByText("Podaj treść artykułu.")).toBeVisible();
  });
});
