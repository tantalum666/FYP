<?php
/**
 * MU plugin for an isolated WooCommerce development shop using only Dummy Payments.
 * Never install on a merchant store. A reference is claimed before the test gateway runs.
 */
namespace Alice\WooDemo;

use Automattic\WooCommerce\StoreApi\Exceptions\RouteException;

defined('ABSPATH') || exit;
if (DB_NAME !== 'alice_demo_only' || wp_get_environment_type() !== 'local') {
    return;
}
add_filter('pre_wp_mail', '__return_true', PHP_INT_MAX);

function ready() {
    $settings = get_option('woocommerce_dummy_settings', []);
    return home_url() === 'http://127.0.0.1:18995'
        && get_woocommerce_currency() === 'HKD'
        && class_exists('WC_Gateway_Dummy')
        && ($settings['enabled'] ?? '') === 'yes'
        && ($settings['result'] ?? '') === 'success'
        && defined('WP_HTTP_BLOCK_EXTERNAL') && WP_HTTP_BLOCK_EXTERNAL;
}

function authorized() {
    $key = $_SERVER['HTTP_X_ALICE_DEMO_KEY'] ?? '';
    return strlen($key) >= 32
        && hash_equals((string) get_option('alice_demo_key_hash', ''), hash('sha256', $key));
}

function order_facts($order) {
    $items = $order->get_items();
    if (count($items) !== 1 || $order->get_payment_method() !== 'dummy'
        || $order->get_customer_id() !== 0 || $order->get_currency() !== 'HKD'
        || $order->get_total_refunded() != 0 || $order->get_total_tax() != 0
        || $order->get_shipping_total() != 0 || $order->get_discount_total() != 0
        || count($order->get_fees()) !== 0) {
        return null;
    }
    $item = reset($items);
    $product = $item->get_product();
    if (!$product || !$product->is_virtual() || !$product->is_type('simple')
        || !str_starts_with($product->get_sku(), 'DEMO-')
        || $order->get_total() != $item->get_total()) {
        return null;
    }
    return [
        'product' => $product->get_id(), 'sku' => $product->get_sku(),
        'units' => $item->get_quantity(), 'currency' => 'HKD',
        'total_minor' => (int) round($order->get_total() * 100),
    ];
}

function guard($context) {
    $ref = $_SERVER['HTTP_X_ALICE_REFERENCE'] ?? '';
    $order = $context->order;
    $facts = order_facts($order);
    if (!ready() || !authorized() || !preg_match('/^[a-f0-9]{32}$/D', $ref)
        || $context->payment_method !== 'dummy' || !$facts || $facts['total_minor'] < 1
        || $facts['sku'] !== ($_SERVER['HTTP_X_ALICE_SKU'] ?? '')
        || $facts['product'] !== (int) ($_SERVER['HTTP_X_ALICE_PRODUCT'] ?? 0)
        || $facts['units'] !== (int) ($_SERVER['HTTP_X_ALICE_UNITS'] ?? 0)
        || $facts['total_minor'] !== (int) ($_SERVER['HTTP_X_ALICE_TOTAL'] ?? 0)) {
        throw new RouteException('alice_review_changed', 'Unverified test order.', 409);
    }
    if (!add_option('alice_demo_order_' . $ref, $order->get_id(), '', false)) {
        throw new RouteException('alice_review_used', 'Test reference already claimed.', 409);
    }
    $order->update_meta_data('_alice_demo_reference', $ref);
    $order->update_meta_data('_alice_demo_terms', wp_json_encode($facts));
    $order->save_meta_data();
}

add_action('woocommerce_rest_checkout_process_payment_with_context', __NAMESPACE__.'\guard', -PHP_INT_MAX);

add_action('rest_api_init', static function () {
    $base = ['methods' => 'GET', 'permission_callback' => static fn() => authorized() && ready()];
    register_rest_route('alice-demo/v1', '/status', $base + ['callback' => static fn() => [
        'test_only' => true, 'gateway' => 'dummy', 'currency' => 'HKD',
    ]]);
    register_rest_route('alice-demo/v1', '/orders/(?P<ref>[a-f0-9]{32})', $base + ['callback' => static function ($r) {
        $ref = $r['ref'];
        $id = get_option('alice_demo_order_' . $ref);
        if (!$id) {
            return ['found' => false];
        }
        $order = wc_get_order($id);
        if (!$order || $order->get_meta('_alice_demo_reference') !== $ref
            || !($facts = order_facts($order))
            || wp_json_encode($facts) !== $order->get_meta('_alice_demo_terms')) {
            return new \WP_Error('unverified', 'Review the test order.', ['status' => 409]);
        }
        return $facts + [
            'found' => true, 'reference' => $ref, 'gateway' => $order->get_payment_method(),
            'id' => $order->get_id(), 'status' => $order->get_status(),
            'paid' => $order->is_paid() && (bool) $order->get_date_paid(),
        ];
    }]);
});
