import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

test('PremiumPage active banner and CTA omit days_remaining while keeping plan durations intact', () => {
  const src = fs.readFileSync(path.join(__dirname, '../src/components/PremiumPage.jsx'), 'utf8');
  assert.ok(!src.includes('premium-active-days'), 'active banner must not render premium-active-days');
  assert.ok(!src.includes('subscription.days_remaining'), 'PremiumPage must not render subscription.days_remaining');
  assert.ok(src.includes('`Gói đang kích hoạt: Aura ${subscription.tier.toUpperCase()}`'));
  assert.ok(src.includes('`Active plan: Aura ${subscription.tier.toUpperCase()}`'));
  assert.ok(src.includes("t('Gói đang kích hoạt', 'Active Plan')"));
  assert.ok(src.includes('days: 30'));
  assert.ok(src.includes('days: 365'));
});

test('PremiumCheckoutPage guards simulation availability and distinguishes simulated vs live PayPal Sandbox', () => {
  const checkoutSrc = fs.readFileSync(path.join(__dirname, '../src/components/PremiumCheckoutPage.jsx'), 'utf8');
  assert.ok(checkoutSrc.includes('order.simulation_available !== false'));
  assert.ok(checkoutSrc.includes("t('Thẻ mẫu (Mô phỏng)', 'Sample Card (Simulated)')"));
  assert.ok(checkoutSrc.includes("t('PayPal nhanh (Mô phỏng)', 'PayPal Instant (Simulated)')"));
  assert.ok(checkoutSrc.includes("return 'PayPal Sandbox';"));

  const historySrc = fs.readFileSync(path.join(__dirname, '../src/components/PaymentHistoryPage.jsx'), 'utf8');
  assert.ok(historySrc.includes("t('Thẻ (Mô phỏng)', 'Card (Simulated)')"));
  assert.ok(historySrc.includes("t('PayPal nhanh (Mô phỏng)', 'PayPal Instant (Simulated)')"));
  assert.ok(historySrc.includes("return 'PayPal Sandbox';"));
});
