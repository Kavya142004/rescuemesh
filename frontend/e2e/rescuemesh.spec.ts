import { expect, test, type Page } from "@playwright/test";

const password = "correct-horse-battery";
const demoPassword = process.env.DEMO_PASSWORD ?? "demo-pass-12345";

async function signIn(page: Page, email: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(demoPassword);
  await page.getByRole("button", { name: "Sign in" }).click();
}

test("a message reaches the center although stations break down", async ({
  page,
  browser,
}) => {
  const center = await browser.newPage();
  await signIn(center, "coordinator@example.com");
  await center.getByRole("button", { name: "Repair all" }).click();
  await expect(center.getByText("18 of 18 stations are on")).toBeVisible();
  await expect(center.getByText(/have no way to the center/)).toBeHidden({
    timeout: 20_000,
  });

  await center.getByRole("button", { name: "Break three stations" }).click();
  await expect(center.getByText("15 of 18 stations are on")).toBeVisible();
  // It may cut off a station, but the network notices it and is ready again
  await expect(
    center.getByText(/after \d+(\.\d)? seconds/).first(),
  ).toBeVisible({ timeout: 20_000 });

  await page.goto("/register");
  await page.getByLabel("Full name").fill("Test Citizen");
  await page.getByLabel("Email").fill(`citizen-${Date.now()}@example.com`);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByRole("link", { name: "Write a message" }).first().click();
  const station = page
    .getByRole("button", { name: /, on$/ })
    .filter({ hasNotText: "Rescue center" });
  await station.first().click();
  const text = `Two people are injured, we need a doctor ${Date.now()}`;
  await page.getByLabel("What do you need?").fill(text);
  await expect(page.getByText("Urgency: life in danger")).toBeVisible();
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText(/^Arrived after/)).toBeVisible({
    timeout: 20_000,
  });
  await expect(page.getByText(/^The receipt was back after/)).toBeVisible();

  await center.getByRole("link", { name: "Messages" }).click();
  await center.getByRole("link", { name: new RegExp(text) }).click();
  await center.getByLabel("Your answer").fill("A doctor comes in 20 minutes");
  await center.getByRole("button", { name: "Send over the network" }).click();
  await center.getByRole("button", { name: "Help was sent" }).click();
  await expect(page.getByText("A doctor comes in 20 minutes")).toBeVisible();
  await expect(page.getByText(/^Help was sent at/)).toBeVisible();
});

test("a station without power keeps the message until it is back", async ({
  page,
}) => {
  await signIn(page, "coordinator@example.com");
  await page.getByRole("button", { name: "Repair all" }).click();
  await page.getByRole("button", { name: /^Stadium/ }).click();
  await page.getByRole("button", { name: "Cut the power" }).click();
  await expect(page.getByText("No power. Messages wait")).toBeVisible();
  await page.getByRole("link", { name: "Write from here" }).click();
  await page
    .getByLabel("What do you need?")
    .fill("We need water in the stadium");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("Waits for a way")).toBeVisible();
  const address = page.url();

  await page.getByRole("link", { name: "Network" }).click();
  await page.getByRole("button", { name: /^Stadium/ }).click();
  await page.getByRole("button", { name: "Power on" }).click();
  await page.goto(address);
  await expect(page.getByText(/^Arrived after/)).toBeVisible({
    timeout: 30_000,
  });
});
