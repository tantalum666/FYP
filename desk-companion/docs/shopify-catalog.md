# Shop for real products

Ordinary owner text shopping starts in the real Shopify Global Catalog. The owner can describe a product or add quantity and options in separate replies. An explicit request for the FYP test shop goes to its own inventory. A test of the shopping feature can still start with real offers. The direct read shortcut remains “查真实商品 A5 dotted notebook” or “Search Shopify for A5 dotted notebooks”.

Shopify receives product keywords, country, currency and an optional unit-price limit or color and size. Alice checks the concrete color and size again using the returned variant options. The buyer can see the merchant, variant, current unit price and any rating supplied for this variant. A requested quantity is carried to the merchant quote. Delivery and tax are established at checkout.

Opening an option looks up the same variant and seller again. The app preserves the full product and checkout URLs Shopify supplies, including their attribution parameters. Unavailable, over-budget or mismatched variants cannot supply a checkout handoff. The merchant determines its delivery charges, taxes, checkout currency and payment options. [Shopify Global Catalog](https://shopify.dev/docs/agents/catalog/global-catalog).

A catalogue result belongs to the current login, workspace and conversation. Offers live for up to nine minutes in process memory. Chat history retains the search request, observation time and an expiring handle. A backgrounded page releases its displayed offers. The buyer can request new prices after expiry. A fixed, public, read-only agent profile identifies FYP to the catalogue. [Agent profile](../integrations/shopify/agent-profile.json).

The classroom desk uses a separate WooCommerce test shop for its complete purchase, repeat order and refund. Its test Visa is enrolled only with the FYP sandbox merchant. The optional Shop account and Shop Pay require their own application registration, shopper sign-in and payment confirmation. [Classroom checkout](classroom-commerce.md) · [Shop authentication](https://shop.dev/docs/authentication) · [Shop checkout](https://shop.dev/docs/checkout).

## Read a merchant checkout in Alice

After checking one variant, choose a quantity and **Get merchant checkout details**. The separate Shop MCP guest connection asks that seller for an unpaid checkout using the exact variant and delivery country. The buyer sees the merchant’s own currency, item, quantity, total components, disclosures and policy links. A merchant may require an address, tax calculation or other interaction on its own page. Alice passes the full continuation link back to this buyer. **Check this checkout again** reads the same, private merchant checkout.

Creating a checkout carries a single UUID for that purchase draft. An uncertain acknowledgement can repeat the original arguments and UUID. A known checkout is only reread. The app retains the merchant checkout key in the same short-lived, owner-scoped memory as its quote. The logged-in shopper wallet and the Shop operation that completes a production payment are outside this guest adapter. [Shop checkout](https://shop.dev/docs/checkout) · [Receipt from the ordinary Web entry](../../output/qa/2026-12-03-classroom-commerce/verification.md).

## Test checkout on Shopify

A Shopify dev store can use the Test payment gateway. A verified real selection can supply the variant, quantity, public price and seller reference for a separate test cart in a Group 2 dev store. That store needs its own enrolled variant and a verified test-only payment configuration. Its checkout shows the test store identity and its own total. A completed simulation requires an order readback with the Shopify test flag. The existing live merchant cart uses that merchant's Shopify configuration. [Shopify dev stores](https://shopify.dev/docs/apps/build/stores/development-stores) · [Test gateway](https://help.shopify.com/en/manual/checkout-settings/test-orders/processing-test-order).
