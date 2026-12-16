import { expect, test } from "@playwright/test";

test.describe("Application Navigation E2E", () => {
  test("navigates across Home, About, and Technologies routes", async ({
    page,
  }) => {
    await page.goto("/");

    await expect(
      page.getByRole("heading", {
        level: 1,
        name: "Nowoczesny interfejs w stylu",
      })
    ).toBeVisible();

    await page.getByRole("main").getByRole("link", { name: /O mnie/i }).click();
    await expect(page).toHaveURL(/\/about$/);
    await expect(
      page.getByRole("heading", { level: 1, name: "O mnie" })
    ).toBeVisible();

    await page
      .getByRole("navigation", { name: "Nawigacja główna" })
      .getByRole("link", { name: "Technologie" })
      .click();
    await expect(page).toHaveURL(/\/technologies$/);
    await expect(
      page.getByRole("heading", { level: 1, name: "Użyte technologie" })
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { level: 2, name: /Next\.js/ })
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { level: 2, name: /React/ })
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { level: 2, name: /Tailwind CSS/ })
    ).toBeVisible();

    await page.getByRole("main").getByRole("link", { name: /Strona główna/i }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(
      page.getByRole("heading", {
        level: 1,
        name: "Nowoczesny interfejs w stylu",
      })
    ).toBeVisible();
  });

  test("returns 404 for removed legacy Polish routes", async ({ page }) => {
    const aboutLegacy = await page.goto("/o-mnie");
    expect(aboutLegacy?.status()).toBe(404);

    const techLegacy = await page.goto("/technologie");
    expect(techLegacy?.status()).toBe(404);
  });
});
