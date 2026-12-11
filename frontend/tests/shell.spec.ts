import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("gateway serves the SPA and preserves API and asset responses", async ({ page, request }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/dashboard$/);
  await expect(page.getByRole("heading", { level: 1, name: "Tổng quan" })).toBeVisible();
  await expect(page.getByText("Đã kết nối", { exact: true })).toBeVisible();
  await expect(page.getByText("Chưa có dữ liệu lịch để hiển thị")).toBeVisible();

  await page.getByRole("link", { name: "Học sinh", exact: true }).click();
  await expect(page).toHaveURL(/\/students$/);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Học sinh" })).toBeVisible();
  await expect(page).toHaveTitle("Học sinh · TCMS");
  await expect(page.getByText("Tính năng chưa khả dụng")).toBeVisible();
  await page.goto("/unknown-route");
  await expect(page.getByText("Không tìm thấy trang này")).toBeVisible();

  const health = await request.get("/health/ready");
  expect(health.status()).toBe(200);
  expect(await health.json()).toEqual({ status: "ready" });
  const missingApi = await request.get("/api/missing");
  expect(missingApi.status()).toBe(404);
  expect((await missingApi.json()).error.code).toBe("NOT_FOUND");
  expect((await request.get("/assets/missing.js")).status()).toBe(404);
});

test("a slow or unsuccessful API does not display connected or empty states", async ({ page }) => {
  let finishRequest!: () => void;
  const waitForCheck = new Promise<void>((resolve) => { finishRequest = resolve; });
  let failing = true;
  await page.route("**/health/ready", async (route) => {
    if (!failing) return route.continue();
    await waitForCheck;
    await route.fulfill({
      status: 503,
      json: { error: { code: "SERVICE_UNAVAILABLE", message: "synthetic-private-details", details: {}, request_id: "test" } },
    });
  });

  await page.goto("/dashboard");
  await expect(page.getByText("Đang tải lịch tuần", { exact: true })).toBeAttached();
  await expect(page.getByText("Đã kết nối", { exact: true })).toHaveCount(0);
  finishRequest();
  await expect(page.getByRole("alert")).toContainText("Không tải được lịch");
  await expect(page.getByText("Đã kết nối", { exact: true })).toHaveCount(0);
  await expect(page.getByText("Chưa có dữ liệu lịch để hiển thị")).toHaveCount(0);
  await expect(page.getByText("synthetic-private-details")).toHaveCount(0);

  failing = false;
  await page.getByRole("button", { name: "Thử lại" }).click();
  await expect(page.getByText("Đã kết nối", { exact: true })).toBeVisible();
  await expect(page.getByText("Chưa có dữ liệu lịch để hiển thị")).toBeVisible();
});

test("week navigation retains selections through year boundaries and back", async ({ page }) => {
  await page.goto("/dashboard?date=2026-12-31");
  await expect(page.getByTestId("week-range")).toHaveText("28/12/2026 – 03/01/2027");
  await page.getByRole("button", { name: "Tuần sau" }).click();
  await expect(page.getByTestId("week-range")).toHaveText("04/01/2027 – 10/01/2027");
  await page.goBack();
  await expect(page.getByTestId("week-range")).toHaveText("28/12/2026 – 03/01/2027");
  await page.getByRole("button", { name: "Hôm nay" }).click();
  await expect(page.locator('button[aria-current="date"]')).toHaveAttribute("aria-pressed", "true");
});

test("a network failure remains an error until a successful request", async ({ page }) => {
  await page.route("**/api/v1", (route) => route.abort("internetdisconnected"));
  await page.goto("/dashboard");
  await expect(page.getByRole("alert")).toContainText("Kiểm tra kết nối mạng");
  await expect(page.getByText("Đã kết nối", { exact: true })).toHaveCount(0);
  await page.unroute("**/api/v1");
  await page.getByRole("button", { name: "Thử lại" }).click();
  await expect(page.getByText("Đã kết nối", { exact: true })).toBeVisible();
});

for (const [width, height] of [[1440, 900], [1280, 720], [768, 1024], [390, 844], [320, 740]]) {
  test(`navigation, seven dates and accessibility at ${width}×${height}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/dashboard");
    await expect(page.getByText("Đã kết nối", { exact: true })).toBeVisible();
    await expect(page.getByRole("group", { name: "Chọn ngày trong tuần" }).getByRole("button")).toHaveCount(7);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
    expect(violations.map(({ id, nodes }) => ({ id, nodes: nodes.map(({ target }) => target) }))).toEqual([]);
  });
}

test("mobile drawer traps focus, supports Escape and navigates", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/dashboard");
  const trigger = page.getByRole("button", { name: "Mở điều hướng" });
  await trigger.focus();
  await page.keyboard.press("Enter");
  const drawer = page.getByRole("dialog", { name: "Menu TCMS" });
  await expect(drawer).toBeVisible();
  await page.keyboard.press("Tab");
  expect(await drawer.evaluate((node) => node.contains(document.activeElement))).toBe(true);
  await page.keyboard.press("Escape");
  await expect(drawer).toBeHidden();
  await expect(trigger).toBeFocused();
  await trigger.click();
  await drawer.getByRole("link", { name: "Giáo viên", exact: true }).click();
  await expect(drawer).toBeHidden();
  await expect(page.getByRole("heading", { level: 1, name: "Giáo viên" })).toBeVisible();
});

test("desktop sidebar can be collapsed and expanded by keyboard", async ({ page }) => {
  await page.goto("/dashboard");
  await page.getByRole("button", { name: "Thu gọn thanh bên" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Mở rộng thanh bên" })).toBeFocused();
  await expect(page.getByRole("link", { name: "Lịch học", exact: true })).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Thu gọn thanh bên" })).toBeFocused();
});
