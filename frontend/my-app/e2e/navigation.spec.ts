import { expect, test } from "@playwright/test";

test.describe("Application Navigation E2E", () => {
  test("navigates across Home, About, and Technologies routes", async ({
    page,
  }) => {
    await page.goto("/");

    await expect(page.locator("h1")).toContainText("Material Design");

    await page.getByRole("main").getByRole("link", { name: /O mnie/i }).click();
    await expect(page).toHaveURL(/\/about$/);
    await expect(page.locator("h1")).toHaveText("O mnie");

    await page
      .getByRole("navigation", { name: "Nawigacja główna" })
      .getByRole("link", { name: "Technologie" })
      .click();
    await expect(page).toHaveURL(/\/technologies$/);
    await expect(page.locator("h1")).toHaveText("Użyte technologie");
    await expect(page.getByText("Next.js 16")).toBeVisible();
    await expect(page.getByText("React 19")).toBeVisible();
    await expect(page.getByText("Tailwind CSS 4")).toBeVisible();

    await page.getByRole("main").getByRole("link", { name: /Strona główna/i }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.locator("h1")).toContainText("Material Design");
  });

  test("returns 404 for removed legacy Polish routes", async ({ page }) => {
    const aboutLegacy = await page.goto("/o-mnie");
    expect(aboutLegacy?.status()).toBe(404);

    const techLegacy = await page.goto("/technologie");
    expect(techLegacy?.status()).toBe(404);
  });
});
