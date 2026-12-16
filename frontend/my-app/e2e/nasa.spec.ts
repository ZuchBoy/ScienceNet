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
                    title: "Supernova Remnant Cassiopeia A",
                    description:
                      "Full scientific article explaining the Supernova remnant expansion.",
                    date_created: "2024-06-15T00:00:00Z",
                    center: "CXC",
                    media_type: "image",
                  },
                ],
                links: [
                  {
                    href: "https://images-assets.nasa.gov/image/PIA00001/PIA00001~thumb.jpg",
                    rel: "preview",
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
      page.getByRole("heading", { name: "Supernova Remnant Cassiopeia A" }).first()
    ).toBeVisible();

    await page.getByRole("button", { name: "Czytaj artykuł" }).click();
    const articleModal = page.getByRole("dialog");
    await expect(articleModal).toContainText(
      "Full scientific article explaining the Supernova remnant expansion."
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
