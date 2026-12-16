import { expect, test } from "@playwright/test";

test.describe("NASA Explorer E2E", () => {
  test("searches Supernova, filters articles and pictures, and opens modals", async ({
    page,
  }) => {
    await page.route("http://127.0.0.1:8000/", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ message: "Welcome to FastAPI" }),
      });
    });

    await page.route("http://127.0.0.1:8000/search*", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          collection: {
            items: [
              {
                data: [
                  {
                    nasa_id: "PIA00001",
                    title: "Pozostałość supernowej Kasjopei A",
                    title_en: "Supernova Remnant Cassiopeia A",
                    title_pl: "Pozostałość supernowej Kasjopei A",
                    description:
                      "Pełny artykuł naukowy o rozprzestrzenianiu się pozostałości supernowej.",
                    description_en:
                      "Full scientific article explaining the Supernova remnant expansion.",
                    description_pl:
                      "Pełny artykuł naukowy o rozprzestrzenianiu się pozostałości supernowej.",
                    date_created: "2024-06-15T00:00:00Z",
                    center: "CXC",
                    media_type: "image",
                    translation_status: "completed",
                  },
                ],
                links: [
                  {
                    href: "https://images-assets.nasa.gov/image/PIA00001/PIA00001~thumb.jpg",
                    rel: "preview",
                  },
                ],
              },
              {
                data: [
                  {
                    nasa_id: "PIA00002",
                    title: "English fallback title",
                    title_en: "English fallback title",
                    title_pl: null,
                    description: "English fallback description.",
                    description_en: "English fallback description.",
                    description_pl: null,
                    translation_status: "translation_failed",
                    media_type: "article",
                  },
                ],
              },
            ],
          },
        }),
      });
    });

    await page.goto("/nasa");

    await expect(page.getByText("Welcome to FastAPI")).toBeVisible();
    await expect(
      page
        .getByRole("heading", { name: "Pozostałość supernowej Kasjopei A" })
        .first()
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "English fallback title" })
    ).toBeVisible();

    await page
      .getByRole("article")
      .filter({ hasText: "PIA00001" })
      .getByRole("button", { name: "Czytaj artykuł" })
      .click();
    const articleModal = page.getByRole("dialog");
    await expect(articleModal).toContainText(
      "Pełny artykuł naukowy o rozprzestrzenianiu się pozostałości supernowej."
    );
    await articleModal.getByRole("button", { name: "Zamknij" }).click();
    await expect(articleModal).toBeHidden();

    await page.getByRole("button", { name: "Zdjęcia" }).click();
    await page.getByRole("button", { name: "Zobacz zdjęcie" }).click();
    const pictureModal = page.getByRole("dialog");
    await expect(pictureModal.locator("img")).toBeVisible();
    await pictureModal.getByRole("button", { name: "Zamknij" }).click();
    await expect(pictureModal).toBeHidden();
  });
});
