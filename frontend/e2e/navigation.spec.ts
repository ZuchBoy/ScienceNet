import { expect, test, type Page } from "@playwright/test";

async function mockBackend(page: Page) {
  await page.route("http://127.0.0.1:8000/", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ message: "Backend online" }),
    });
  });
  await page.route("http://127.0.0.1:8000/search*", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ collection: { items: [] } }),
    });
  });
  await page.route("http://127.0.0.1:8000/articles*", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify([]),
    });
  });
}

test.describe("ScienceNet navigation E2E", () => {
  test("shows NASA Explorer at home and navigates to articles and technologies", async ({
    page,
  }) => {
    await mockBackend(page);
    await page.goto("/");

    await expect(
      page.getByRole("heading", {
        level: 1,
        name: "Przeglądarka artykułów i zdjęć NASA",
      })
    ).toBeVisible();
    await expect(page).toHaveTitle("ScienceNet");
    const navigation = page.getByRole("navigation", {
      name: "Nawigacja główna",
    });
    await expect(navigation.getByRole("link")).toHaveCount(3);
    await expect(navigation.getByRole("link").nth(0)).toHaveText("Strona główna");
    await expect(navigation.getByRole("link").nth(1)).toHaveText("Artykuły");
    await expect(navigation.getByRole("link").nth(2)).toHaveText("Technologie");
    await expect(page.getByRole("link", { name: "ScienceNet" })).toBeVisible();

    await navigation.getByRole("link", { name: "Artykuły" }).click();
    await expect(page).toHaveURL(/\/articles$/);
    await expect(
      page.getByRole("heading", { name: "Moje artykuły" })
    ).toBeVisible();
    await expect(
      navigation.getByRole("link", { name: "Artykuły" })
    ).toHaveClass(/bg-primary-container/);

    await navigation.getByRole("link", { name: "Technologie" }).click();
    await expect(page).toHaveURL(/\/technologies$/);
    await expect(
      page.getByRole("heading", { name: "Użyte technologie" })
    ).toBeVisible();
    await expect(
      navigation.getByRole("link", { name: "Technologie" })
    ).toHaveClass(/bg-primary-container/);

    await page.getByRole("link", { name: "ScienceNet" }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(
      page.getByRole("heading", {
        level: 1,
        name: "Przeglądarka artykułów i zdjęć NASA",
      })
    ).toBeVisible();
  });

  test("keeps all navigation links usable on a mobile viewport", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await mockBackend(page);
    await page.goto("/");

    const navigation = page.getByRole("navigation", {
      name: "Nawigacja główna",
    });
    await expect(navigation).toBeVisible();
    await expect(navigation.getByRole("link")).toHaveCount(3);
    await navigation.getByRole("link", { name: "Technologie" }).click();
    await expect(page).toHaveURL(/\/technologies$/);
    await expect(
      navigation.getByRole("link", { name: "Technologie" })
    ).toHaveClass(/bg-primary-container/);
  });

  test("does not expose the removed About page", async ({ page }) => {
    const response = await page.goto("/about");
    expect(response?.status()).toBe(404);
  });
});
