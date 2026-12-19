import { expect, test } from "@playwright/test";

test("ticket to cited draft to human review to quality dashboard", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Offline extractive (not an LLM)")).toBeVisible();

  await page.getByRole("button", { name: "Rate limit" }).click();
  await page.getByRole("button", { name: "Draft reply" }).click();
  await expect(page.getByRole("status")).toContainText("review queue");
  await page.getByRole("button", { name: /Source \d: API and webhooks, Rate limits/ }).first().click();
  await expect(page.locator(".sources li.active")).toContainText("120 requests per minute");

  await page.getByRole("button", { name: "Not covered" }).click();
  await page.getByRole("button", { name: "Draft reply" }).click();
  await expect(page.getByRole("status")).toContainText("does not cover");

  await page.getByRole("button", { name: "Review queue" }).click();
  await expect(page.getByRole("heading", { name: "Waiting for review (2)" })).toBeVisible();
  const reply = page.getByLabel("Reply text (edit before saving)");
  await reply.fill((await reply.inputValue()) + "\nBack off using the Retry-After header.");
  await page.getByRole("button", { name: "Save edit" }).click();
  await expect(page.getByRole("heading", { name: "Waiting for review (1)" })).toBeVisible();
  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText("The queue is empty.")).toBeVisible();

  await page.getByRole("button", { name: "Quality" }).click();
  await expect(page.getByText("0 of 1 reviewed drafts")).toBeVisible();
  await expect(page.getByText("1 of 1 reviewed", { exact: true })).toBeVisible();
});
