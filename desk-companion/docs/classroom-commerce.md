# Shopping, tickets and hotel reservations in everyday Alice

## 12 December · One conversation

Ordinary shopping starts with real Shopify products. The merchant can return a guest checkout for review. Say “换到测试商店，纯白色 XL T 恤要两件” to request the separate WooCommerce test order. The prices and payment belong to that store. Test flights and hotels use Nuitée. Say “帮我查测试机票” or “帮我订测试酒店”, then supply the trip details. “那我们走一遍测试” can reuse the immediately preceding trip. Select an option by its displayed number or by clicking. A payment still requires a separate confirmation of the verified total.

The 12 December Stripe CLI test enrolment expires on 19 December 2026. Check the merchant and Stripe test Visa again before relying on an older configuration. Expired credentials stop an unsubmitted purchase. A replacement merchant cannot inherit an earlier decision. [Latest checks](../../output/qa/2026-12-12-commerce-continuity/verification.md)

Open [the normal Mac conversation](http://127.0.0.1:8831/?page=assistant&conversation=open). Type “逛测试商店” to compare the enrolled WooCommerce merchant’s delivered prices. For flights, type “帮我买机票” and answer with the route and date, for example “香港去羽田，10号出发，单程”. Alice looks up the ordinary seller’s inventory. To try ticketing, type “用测试卡” after the results. Alice searches Nuitée Air test inventory for the same itinerary and shows a new price for approval.

An approved test purchase uses fictional traveller details and the FYP Stripe test Visa ending in 4242. The ticketing service reads the original airline booking and individual e-tickets before capturing the buyer-approved party total. Regular home, voice and private-context settings apply. The owner’s calendar prompts for a separate decision before saving each trip. [Everyday Mac receipts](../../output/qa/2026-12-03-everyday-purchases/verification.md).

## Enrolment and presentation-day prices

On the ordinary Mac service, the private environment points `DESK_CLASSROOM_MERCHANT_CONFIG` to the existing WooCommerce/Stripe test configuration and `DESK_NUITEE_SANDBOX_PROFILE` to the existing test flight profile. The WooCommerce shop remains a local backend dependency. The signed-in workspace advertises the shop and flight actions separately. Voice exposes only eligible read-only quote tools. The buyer confirms a specific price and passenger or shopping list on screen.

The normal site serves from port 8831. With no options the developer helper prints the normal conversation link. The following optional readiness check uses temporary state to reprice an A5 notebook with delivery and a return flight with checked baggage.

```sh
PYTHONPATH=backend python scripts/classroom_commerce.py \
  --source-env /path/to/private/service.env \
  --merchant-config /path/to/private/test-merchant.json --check-demo
```

Automated integration work can explicitly pass a separate `--state` and `--port` to run disposable fixtures. On the presentation Mac the existing shortcut opens the everyday conversation. The local school materials also include a portable offline recording.

## Classroom exercise

1. Ask for two packs of tissues and one stationery pack delivered to the Hong Kong example address with a total budget of HK$50. Review the matched items and shipping, then approve the displayed total. Open the order receipt.
2. In the same chat, ask for one adult from Hong Kong to Tokyo two weeks from today, returning five days later, with 20 kg of checked luggage. Choose an offer and review each leg and the approved fare. One purchase confirmation authorizes the test Visa. The agency captures it after Nuitée issues the ticket. The receipt shows the merchant, amount, airline locator and ticket number.
3. Reload and check the original order. Ask Alice to cancel and refund the shopping order. Inspect both the original capture and the settled refund.
4. Supplier fares and stock can change. Changed conditions require a fresh review. A missing, expired or mismatched payment or supplier record leaves an explicit pending or failed state.

The agency books the supplier's synthetic inventory using its documented `ACC_CREDIT_CARD` sandbox mode. FYP is the traveller's Stripe test merchant. The older, hosted Nuitée traveller-card flow has a separate payment record. Read the [classroom receipts and test scope](../../output/qa/2026-12-03-classroom-commerce/verification.md), [Nuitée booking contract](https://docs.nuitee.com/reference/post_flights-bookings) and [Stripe manual capture documentation](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method).


## Compare and edit in the classroom conversation

Type **逛测试商店** to compare actual WooCommerce carts. Each choice shows the item price, delivery charge when applicable, and final total. Choose an item, then **Edit basket** to change it in conversation or open the quantity and budget controls. Repricing applies to the original basket. A total above the budget pauses checkout. After a change to the goods or budget, review the new version and approve its final total.

To start directly in test inventory, type “帮我查测试机票”, followed by the airports, dates, number of adults and any checked-bag requirement. Select a flight or type “选最便宜的那班，帮我核价”. The priced review names the test merchant and synthetic passengers. One confirmation authorizes the displayed total for this itinerary. Common typed route and date answers can reach the seller even when the model connection is offline.

You can also give the trip over several chat messages. Give the dates, passenger count and checked baggage, then answer Alice’s airport question. After the options appear, ask “选含托运行李总价最低的那班，帮我核价。” or “Please reprice the cheapest flight including checked baggage.” The existing comparison will open the selected fare for final review. [Verified three-turn purchase](../../output/qa/2026-12-03-classroom-commerce/verification.md#a-buyer-adds-the-airports-and-asks-for-the-lowest-price).

The enrolled test agency accepts one or two fictional adults. The two-person fare comes from the supplier’s total for that party. Alice checks the passenger manifest and matches each issued ticket to its traveller before capturing the group payment. After issuance, **Add to calendar** previews each direction in the desk calendar’s time zone. A separate calendar confirmation saves one private event per direction, with the connecting segments inside that event. The linked entries open on their actual dates.


## Find a previous purchase

Open **Purchase history** in the conversation menu or type “我的购买记录”. Shopping, flight and hotel filters show purchases submitted by the current desk login in that workspace. An entry can show the original merchant order, refund, ticket numbers, hotel confirmation, room and dates. **Verify original purchase** reads the original supplier and payment records again. Opening the history or verifying a receipt never submits, captures, cancels or refunds an order. Another login and a forgotten conversation have separate access boundaries.

## A repeat order with a fresh price

Open **Search products or change budget** on the store comparison to look for a product family or quantity. Prices include the selected delivery and tax returned by the shop. A partial catalogue comparison identifies the size of the checked group. On a paid shopping receipt, choose **Price this basket again** or ask “按上次的购物清单再买一份”. Alice uses the original merchant, selling units and known budget. A new quote and buyer confirmation are required for the next order.

The optional [classroom stationery catalogue](../integrations/woocommerce/seed-classroom-catalogue.php) seeds three fictional products through WP-CLI in the dedicated local `fyp_basket` database. The Mac fixture forwards port 18993 to the store; its WordPress canonical home is `http://127.0.0.1:8993` for the installed checkout guard. Repeating the seed preserves existing prices and stock.

## Compare flight totals and time in transit

After an airport search, choose **Compare totals and travel time**. Each recommendation considers the active request’s passenger count, checked baggage, currency, budget and current supplier evidence. On a return journey the displayed time adds the two directions and their connections. The stay at the destination is excluded. **Recheck this fare** asks the original supplier for the current price. Paying uses the ordinary single purchase confirmation. [Receipt and comparison evidence](../../output/qa/2026-12-03-classroom-commerce/verification.md).

## Cancel a test ticket and verify the original card

Open **Fare conditions** on an issued classroom booking and choose **Get refund estimate**. Review the supplier’s potential refund, penalty, destination and expiry. Confirming cancellation covers everyone in that booking. Final airline amounts can differ from the estimate. Alice sends a cancellation to the original issuer and checks its booking again. For a confirmed cash amount at the classroom agency, it refunds the original test Visa using the bound Stripe purchase and independently verifies the Refund and Charge. An airline voucher remains travel credit. The receipt and purchase history separate supplier amounts from actual card refunds. An uncertain airline response is followed by reads of the original booking. If final refund terms are unavailable, the card amount remains unconfirmed. [Airline and card receipts](../../output/qa/2026-12-03-classroom-commerce/verification.md).

## Previously saved calendar entries

When the airline confirms a cancellation, its receipt lists the original, unmodified flight events the owner saved. The owner can remove those listed entries in one action. Changed, recurring, externally sourced or unrelated events do not qualify. If a calendar event changes during the review, Alice refreshes the decision before removing it.

## Ask Alice to watch a delivered price

On an unpaid basket or a classroom flight search, open **Price alerts** and choose the whole-order target. Alice checks the original test merchant after the page closes. Open the resulting notice and choose **Prepare a fresh quote** to continue in the ordinary checkout. The buyer reviews the exact current amount before paying. [Alert rules and examples](commerce-price-alerts.md).
