# Shop for real products

In an owner conversation, ask “查真实商品 A5 dotted notebook” or “Search Shopify for A5 dotted notebooks”. Choose a delivery market and an optional unit-price limit. Alice queries the Shopify Global Catalog with product keywords, country and currency. The buyer can see the merchant, variant, current unit price and the source link. Stock and the unit price do not establish shipping cost, taxes or arrival time.

Opening an option looks up the same variant and seller again. The app preserves the full product and checkout URLs Shopify supplies, including their attribution parameters. Unavailable, over-budget or mismatched variants cannot supply a checkout handoff. The merchant determines its delivery charges, taxes, checkout currency and payment options. [Shopify Global Catalog](https://shopify.dev/docs/agents/catalog/global-catalog).

A catalogue result belongs to the current login, workspace and conversation. Offers live for up to nine minutes in process memory. Chat history retains the search request, observation time and an expiring handle. A backgrounded page releases its displayed offers. The buyer can request new prices after expiry. A fixed, public, read-only agent profile identifies FYP to the catalogue. [Agent profile](../integrations/shopify/agent-profile.json).

The classroom desk uses a separate WooCommerce test shop for its complete purchase, repeat order and refund. Its test Visa is enrolled only with the FYP sandbox merchant. The optional Shop account and Shop Pay require their own application registration, shopper sign-in and payment confirmation. [Classroom checkout](classroom-commerce.md) · [Shop authentication](https://shop.dev/docs/authentication) · [Shop checkout](https://shop.dev/docs/checkout).
