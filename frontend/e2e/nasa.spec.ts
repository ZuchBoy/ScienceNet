import { expect, test, type Page } from "@playwright/test";

async function mockWelcome(page: Page) {
  await page.route("http://127.0.0.1:8000/", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ message: "Backend online" }),
    });
  });
}

function nasaItem(nasaId: string, title: string) {
  return {
    data: [
      {
        nasa_id: nasaId,
        title,
        description: `Description for ${title}.`,
        date_created: "2025-01-01T00:00:00Z",
        center: "JPL",
      },
    ],
    links: [
      {
        href: `https://images-assets.nasa.gov/image/${nasaId}/${nasaId}~thumb.jpg`,
        rel: "preview",
      },
    ],
  };
}

test.describe("NASA Explorer E2E", () => {
  test("requires a manual query and renders article and picture actions", async ({
    page,
  }) => {
    await mockWelcome(page);
    let searchRequests = 0;
    await page.route("http://127.0.0.1:8000/search*", async (route) => {
      searchRequests += 1;
      const requestUrl = new URL(route.request().url());
      expect(requestUrl.searchParams.get("q")).toBe("Supernova");
      expect(requestUrl.searchParams.get("page")).toBe("1");
      expect(requestUrl.searchParams.get("page_size")).toBe("5");
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          collection: {
            metadata: { total_hits: 2 },
            items: [
              {
                ...nasaItem("PIA00001", "Pozostałość supernowej Kasjopei A"),
                data: [
                  {
                    ...nasaItem("PIA00001", "Pozostałość supernowej Kasjopei A")
                      .data[0],
                    title_en: "Supernova Remnant Cassiopeia A",
                    title_pl: "Pozostałość supernowej Kasjopei A",
                    description: "Pozostałość po supernowej.",
                    description_en: "A supernova remnant.",
                    description_pl: "Pozostałość po supernowej.",
                    translation_status: "completed",
                  },
                ],
              },
              nasaItem("PIA00002", "English fallback title"),
            ],
          },
        }),
      });
    });

    await page.goto("/");
    const input = page.getByRole("searchbox", { name: "Szukaj w NASA" });
    await expect(input).toHaveValue("");
    await expect(page.getByRole("article")).toHaveCount(0);
    expect(searchRequests).toBe(0);

    await input.fill("Supernova");
    await page.getByRole("button", { name: "Szukaj" }).click();

    await expect(
      page.getByRole("heading", {
        name: "Pozostałość supernowej Kasjopei A",
      })
    ).toBeVisible();
    await expect(page.getByRole("heading", { name: "English fallback title" }))
      .toBeVisible();
    await expect(page.getByRole("article")).toHaveCount(2);
    expect(searchRequests).toBe(1);

    const articleCard = page
      .getByRole("article")
      .filter({ hasText: "PIA00001" });
    await articleCard.getByRole("button", { name: "Czytaj artykuł" }).click();
    const articleModal = page.getByRole("dialog");
    await expect(articleModal).toContainText("Pozostałość po supernowej.");
    await articleModal.getByRole("button", { name: "Zamknij" }).click();

    await page.getByRole("button", { name: "Zdjęcia" }).click();
    await page.getByRole("button", { name: "Zobacz zdjęcie" }).first().click();
    const pictureModal = page.getByRole("dialog");
    await expect(pictureModal.locator("img")).toBeVisible();
    await pictureModal.getByRole("button", { name: "Zamknij" }).click();
  });

  test("shows the search spinner and loads server-paginated results", async ({
    page,
  }) => {
    await mockWelcome(page);
    const requestedPages: string[] = [];
    await page.route("http://127.0.0.1:8000/search*", async (route) => {
      const requestUrl = new URL(route.request().url());
      const pageNumber = requestUrl.searchParams.get("page") ?? "1";
      expect(requestUrl.searchParams.get("q")).toBe("Mars");
      expect(requestUrl.searchParams.get("page_size")).toBe("5");
      requestedPages.push(pageNumber);
      await page.waitForTimeout(100);
      const items =
        pageNumber === "1"
          ? Array.from({ length: 5 }, (_, index) =>
              nasaItem(`NASA-${index + 1}`, `Mars result ${index + 1}`)
            )
          : [nasaItem("NASA-6", "Mars result 6"), nasaItem("NASA-7", "Mars result 7")];
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          collection: {
            metadata: { total_hits: 7 },
            items,
          },
        }),
      });
    });

    await page.goto("/");
    await page.getByRole("searchbox", { name: "Szukaj w NASA" }).fill("Mars");
    await page.getByRole("button", { name: "Szukaj" }).click();

    const searchingButton = page.getByRole("button", {
      name: "Wyszukiwanie...",
    });
    await expect(searchingButton).toBeDisabled();
    await expect(page.getByRole("status")).toContainText("Wyszukiwanie trwa");
    await expect(page.getByRole("article")).toHaveCount(5);
    await expect(page.getByText("Strona 1 z 2")).toBeVisible();

    await page.getByRole("button", { name: "Następna strona" }).click();
    await expect(page.getByRole("article")).toHaveCount(2);
    await expect(page.getByText("Strona 2 z 2")).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Następna strona" })
    ).toBeDisabled();
    expect(requestedPages).toEqual(["1", "2"]);
  });
});
